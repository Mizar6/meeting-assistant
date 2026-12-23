"""Capture Windows system audio (WASAPI loopback) + microphone and stream it
to WhisperLiveKit as 16 kHz mono PCM.

No virtual audio cable / VoiceMeeter is required. Requires:
    pip install soundcard numpy websocket-client
"""

from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
import urllib.parse
from datetime import datetime

import numpy as np
import soundcard as sc
import websocket

SAMPLE_RATE = 16000
FRAME = 1600  # 100 ms
MIX_GAIN = 0.7


def list_devices():
    print("Speakers:")
    for speaker in sc.all_speakers():
        loopback = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        print(f"  {speaker.name}  [loopback: {loopback.name}]")
    print("Microphones:")
    for mic in sc.all_microphones(include_loopback=False):
        print(f"  {mic.name}")


def find_speaker(name: str | None):
    if not name:
        speaker = sc.default_speaker()
        if speaker is None:
            raise RuntimeError("No default speaker found")
        return speaker
    for speaker in sc.all_speakers():
        if name.lower() in speaker.name.lower():
            return speaker
    raise RuntimeError(f"No speaker matching: {name}")


def find_microphone(name: str | None):
    if not name:
        return sc.default_microphone()
    for mic in sc.all_microphones(include_loopback=False):
        if name.lower() in mic.name.lower():
            return mic
    raise RuntimeError(f"No microphone matching: {name}")


class CaptureThread(threading.Thread):
    def __init__(self, name: str, recorder, q: queue.Queue, stop_event: threading.Event):
        super().__init__(name=name, daemon=True)
        self.recorder = recorder
        self.q = q
        self.stop_event = stop_event
        self.error = None

    def run(self):
        try:
            with self.recorder as src:
                while not self.stop_event.is_set():
                    data = src.record(numframes=FRAME)
                    if data is None or len(data) == 0:
                        continue
                    data = np.asarray(data, dtype=np.float32)
                    if data.ndim > 1:
                        data = data.mean(axis=1)
                    if len(data) < FRAME:
                        data = np.pad(data, (0, FRAME - len(data)))
                    else:
                        data = data[:FRAME]
                    try:
                        self.q.put_nowait(data)
                    except queue.Full:
                        try:
                            self.q.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            self.q.put_nowait(data)
                        except queue.Full:
                            pass
        except Exception as exc:
            self.error = exc
            self.stop_event.set()


class CaptureSession:
    def __init__(
        self,
        ws_url: str,
        meeting_id: str,
        title: str,
        date: str,
        participants: list | None = None,
        speaker: str | None = None,
        microphone: str | None = None,
    ):
        self.ws_url = ws_url
        self.meeting_id = meeting_id
        self.title = title
        self.date = date
        self.participants = participants or []
        self.speaker = find_speaker(speaker)
        self.microphone = find_microphone(microphone)
        self.loopback = sc.get_microphone(
            id=str(self.speaker.name), include_loopback=True
        )
        self.stop_event = threading.Event()
        self.loop_q: queue.Queue = queue.Queue(maxsize=50)
        self.mic_q: queue.Queue = queue.Queue(maxsize=50)
        self.ws = None
        self.workers = []
        self.mixer = None

    def _url(self):
        params = {
            "language": "auto",
            "mode": "full",
            "meeting_id": self.meeting_id,
            "title": self.title,
            "date": self.date,
        }
        if self.participants:
            params["participants"] = json.dumps(self.participants, ensure_ascii=False)
        return f"{self.ws_url}?{urllib.parse.urlencode(params)}"

    def _send_loop(self):
        try:
            self.ws.send_binary(b"")
            self.ws.settimeout(120)
            deadline = time.time() + 120
            while time.time() < deadline:
                message = self.ws.recv()
                if message and "ready_to_stop" in str(message):
                    break
        except Exception:
            pass

    def _mix_loop(self):
        try:
            self.ws = websocket.create_connection(self._url(), timeout=30, max_size=None)
            self.ws.recv()  # config
            print(json.dumps({"event": "recording", "meeting_id": self.meeting_id}, ensure_ascii=False), flush=True)
            while not self.stop_event.is_set():
                try:
                    loop = self.loop_q.get(timeout=0.5)
                except queue.Empty:
                    loop = np.zeros(FRAME, dtype=np.float32)
                try:
                    mic = self.mic_q.get(timeout=0.05)
                except queue.Empty:
                    mic = np.zeros(FRAME, dtype=np.float32)
                if len(loop) < FRAME:
                    loop = np.pad(loop, (0, FRAME - len(loop)))
                if len(mic) < FRAME:
                    mic = np.pad(mic, (0, FRAME - len(mic)))
                mixed = np.clip((loop[:FRAME] + mic[:FRAME]) * MIX_GAIN, -1, 1)
                pcm = (mixed * 32767).astype(np.int16).tobytes()
                self.ws.send_binary(pcm)
            self._send_loop()
        except Exception as exc:
            print(json.dumps({"event": "error", "message": str(exc)}, ensure_ascii=False), flush=True)
            self.stop_event.set()

    def start(self):
        self.mixer = threading.Thread(target=self._mix_loop, name="mixer", daemon=True)
        self.mixer.start()
        self.workers = [
            CaptureThread("system", self.loopback.recorder(samplerate=SAMPLE_RATE), self.loop_q, self.stop_event),
            CaptureThread("mic", self.microphone.recorder(samplerate=SAMPLE_RATE), self.mic_q, self.stop_event),
        ]
        for worker in self.workers:
            worker.start()

    def stop(self):
        self.stop_event.set()
        for worker in self.workers:
            worker.join(timeout=2)
        if self.mixer:
            self.mixer.join(timeout=30)
        if self.ws:
            try:
                self.ws.close()
            except Exception:
                pass


def main():
    p = argparse.ArgumentParser(description="Capture system audio + microphone to WhisperLiveKit")
    p.add_argument("--meeting-id", default=f"capture-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
    p.add_argument("--title", default="腾讯会议")
    p.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    p.add_argument("--participants-json", default="", help="JSON array, e.g. [{\"speaker\":\"1\",\"name\":\"张三\",\"role\":\"产品经理\"}]")
    p.add_argument("--ws-url", default="ws://127.0.0.1:8000/asr")
    p.add_argument("--speaker", default="", help="speaker name substring; default is system default output")
    p.add_argument("--microphone", default="", help="microphone name substring; default is system default input")
    p.add_argument("--seconds", type=int, default=0, help="auto stop after N seconds (0 = press Enter)")
    p.add_argument("--list-devices", action="store_true")
    args = p.parse_args()

    if args.list_devices:
        list_devices()
        return

    participants = []
    if args.participants_json:
        participants = json.loads(args.participants_json)
        if not isinstance(participants, list):
            raise SystemExit("--participants-json must be a JSON array")

    session = CaptureSession(
        ws_url=args.ws_url,
        meeting_id=args.meeting_id,
        title=args.title,
        date=args.date,
        participants=participants,
        speaker=args.speaker or None,
        microphone=args.microphone or None,
    )
    print(json.dumps({"event": "starting", "meeting_id": session.meeting_id, "speaker": session.speaker.name, "microphone": session.microphone.name}, ensure_ascii=False), flush=True)
    session.start()
    try:
        if args.seconds:
            time.sleep(args.seconds)
        else:
            input("Recording. Press Enter to stop...\n")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        session.stop()
        print(json.dumps({"event": "stopped", "meeting_id": session.meeting_id}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
