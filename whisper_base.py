"""Optional isolated OpenAI Whisper runner. All audio travels over stdin."""

import io
import sys
import wave


def main():
    import numpy as np
    import torch
    import whisper

    torch.set_num_threads(5)
    with wave.open(io.BytesIO(sys.stdin.buffer.read()), "rb") as f:
        samples = (
            np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype("float32")
            / 32768
        )
    model = whisper.load_model(sys.argv[1], device="cpu")
    response = model.transcribe(
        samples, language=sys.argv[2] or None, fp16=False, temperature=0, verbose=None
    )
    print(response["text"].strip()[:500])


if __name__ == "__main__":
    main()
