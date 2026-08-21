"""Speech in, speech out - a calm, ordinary voice.

Talks to a speech-to-speech realtime server (the HuggingFace
`speech-to-speech` project, or anything exposing the same OpenAI realtime
websocket). That server does voice activity detection, speech to text and
text to speech; this file only moves audio and hands the words to the
Companion.

There is NO voice cloning and NO character here on purpose: a person with
dementia is best served by a plain, clear, slightly slow voice that never
pretends to be someone they know.

Optional dependencies: sounddevice, numpy, openai. If any are missing the
app falls back to the text console and says so.
"""
from __future__ import annotations

import asyncio
import base64
import queue
import threading

SAMPLE_RATE = 16000
BLOCK = 512


def voice_available() -> tuple[bool, str]:
    """(usable, why not) - checked before we promise the caregiver audio."""
    missing, broken = [], []
    for mod in ("sounddevice", "numpy", "openai"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
        except Exception as exc:  # noqa: BLE001
            # sounddevice raises OSError when PortAudio / the sound card is
            # absent - a headless server, for instance. Fall back to text
            # rather than crash on a machine someone depends on.
            broken.append(f"{mod} ({exc})")
    if missing:
        return False, ("not installed: " + ", ".join(missing) +
                       "  ->  pip install " + " ".join(missing))
    if broken:
        return False, ("audio not usable here: " + "; ".join(broken) +
                       "  ->  on Linux try: sudo apt install libportaudio2")
    return True, ""


class VoiceLoop:
    """Microphone -> speech server -> companion -> speaker.

    The companion decides WHAT to say; the server only turns it into sound,
    so the reminder logic and the gentle wording are identical whether the
    person is using voice or text.
    """

    def __init__(self, companion, host: str = "127.0.0.1", port: int = 8765,
                 speaker: str = "Aiden", on_text=None):
        self.companion = companion
        self.host = host
        self.port = port
        self.speaker = speaker
        self.on_text = on_text or (lambda who, text: None)
        self.mic_q: queue.Queue[bytes] = queue.Queue(maxsize=256)
        self.play_buf = bytearray()
        self.play_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.conn = None
        self.speaking = False

    # ------------------------------------------------------------ audio devices
    def _start_audio(self, input_device=None, output_device=None):
        import sounddevice as sd

        def on_mic(indata, _frames, _t, _status):
            try:
                self.mic_q.put_nowait(bytes(indata))
            except queue.Full:
                pass

        def on_speaker(outdata, _frames, _t, _status):
            need = len(outdata)
            with self.play_lock:
                have = min(need, len(self.play_buf))
                if have:
                    outdata[:have] = self.play_buf[:have]
                    del self.play_buf[:have]
                if have < need:
                    outdata[have:] = b"\x00" * (need - have)

        self._in = sd.RawInputStream(samplerate=SAMPLE_RATE, channels=1,
                                     dtype="int16", blocksize=BLOCK,
                                     device=input_device, callback=on_mic)
        self._out = sd.RawOutputStream(samplerate=SAMPLE_RATE, channels=1,
                                       dtype="int16", blocksize=BLOCK,
                                       device=output_device, callback=on_speaker)
        self._in.start()
        self._out.start()

    def _stop_audio(self):
        for stream in ("_in", "_out"):
            s = getattr(self, stream, None)
            if s is not None:
                try:
                    s.stop()
                    s.close()
                except Exception:  # noqa: BLE001
                    pass

    def clear_playback(self):
        with self.play_lock:
            self.play_buf.clear()

    # ------------------------------------------------------------------ speaking
    async def say(self, text: str):
        """Have the server speak a line the companion composed."""
        if not text or self.conn is None:
            return
        self.on_text("companion", text)
        await self.conn.send({
            "type": "conversation.item.create",
            "item": {"type": "message", "role": "assistant",
                     "content": [{"type": "text", "text": text}]}})
        await self.conn.send({"type": "response.create",
                              "response": {"instructions": _speak_exactly(text)}})

    # ---------------------------------------------------------------- main loop
    async def run(self, input_device=None, output_device=None):
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key="not-needed",
                             base_url=f"http://{self.host}:{self.port}/v1",
                             websocket_base_url=f"ws://{self.host}:{self.port}/v1")
        self._start_audio(input_device, output_device)
        try:
            while not self.stop_event.is_set():
                try:
                    async with client.realtime.connect(model="local") as conn:
                        self.conn = conn
                        await conn.send({"type": "session.update", "session": {
                            "type": "realtime",
                            "instructions": self.companion.system_prompt(),
                            "audio": {"input": {"turn_detection": {
                                "type": "server_vad", "interrupt_response": True}},
                                "output": {}}}})
                        self.on_text("system", "connected to the voice server")
                        await self.say(self.companion.greeting())
                        await asyncio.gather(self._pump_mic(), self._read_events(),
                                             self._tick())
                except Exception as exc:  # noqa: BLE001
                    if self.stop_event.is_set():
                        break
                    self.conn = None
                    self.on_text("system", f"voice server lost ({type(exc).__name__});"
                                           " trying again in 5 seconds")
                    await asyncio.sleep(5)
        finally:
            self._stop_audio()

    async def _pump_mic(self):
        while not self.stop_event.is_set():
            try:
                chunk = self.mic_q.get_nowait()
            except queue.Empty:
                await asyncio.sleep(0.01)
                continue
            if self.conn is not None:
                try:
                    await self.conn.send({
                        "type": "input_audio_buffer.append",
                        "audio": base64.b64encode(chunk).decode("ascii")})
                except Exception:  # noqa: BLE001
                    return

    async def _read_events(self):
        while not self.stop_event.is_set():
            event = await self.conn.recv()
            kind = event.type
            if kind == "input_audio_buffer.speech_started":
                self.clear_playback()          # the person speaks, we stop
            elif kind == "conversation.item.input_audio_transcription.completed":
                said = (event.transcript or "").strip()
                if not said:
                    continue
                self.on_text("person", said)
                reply = await asyncio.to_thread(self.companion.hear, said)
                if reply:
                    await self.say(reply)
            elif kind == "response.output_audio.delta":
                with self.play_lock:
                    self.play_buf.extend(base64.b64decode(event.delta))
            elif kind == "error":
                self.on_text("system", f"voice server: {event.error.message}")

    async def _tick(self):
        """Reminders and check-ins, on the same gentle schedule as text mode."""
        while not self.stop_event.is_set():
            await asyncio.sleep(20)
            line = await asyncio.to_thread(self.companion.tick)
            if line:
                await self.say(line)

    def stop(self):
        self.stop_event.set()


def _speak_exactly(text: str) -> str:
    return ("Say exactly this, warmly, slowly and clearly, and nothing else: "
            + text)
