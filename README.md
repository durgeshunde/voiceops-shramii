# VoiceOps · Repair visit confirmation

**Durgesh Unde** · Shramii AI/ML internship

What happens if a customer asks to move a repair from 9 am to 4 pm, but another caller takes the last opening first? I built VoiceOps around one rule. The customer keeps the original booking until the new one is secured. After a successful move, the next waiting customer gets the old slot in the same transaction.

[**Watch the 3-minute demo**](https://raw.githubusercontent.com/durgeshunde/voiceops-shramii/main/demo/VoiceOps.mp4) · [Download from GitHub](demo/VoiceOps.mp4) · [Interactive replay](https://voiceops-repair-lab.loosecoil32.chatgpt.site)

## Review the submission

| Item | What to look for |
| --- | --- |
| [Agent flow](docs/flow.svg) and [one-page integration design](docs/integration.pdf) | Keypad routing, detail collection, scheduling, human review and booking platform callbacks. |
| [Successful LangSmith trace](https://aws.smith.langchain.com/public/2d3be310-214a-493c-b8ba-bd8fb17d3f8d/r) | A washer repair moves to 16:00, the payment answer comes from FAQ entry F01 and the waiting list fills the opening. |
| [Failed LangSmith trace](https://aws.smith.langchain.com/public/721fc635-1062-464e-9fdb-7a45b8b1eb91/r) | I injected a timeout at Reserve before the SQL commit to check that the original booking survives. |
| [Database walkthrough](docs/databases.md) | Full PostgreSQL schema and schedule query, a saved MongoDB record and the handoff filter. |
| [Eight test cases](docs/results.md) and [saved run](docs/run.json) | Customer inputs, expected and actual decisions, and the reason for each. |
| [Ten JSONL examples](data/training.jsonl) | Five English and five Hindi replies mapped to problem, landmark and time slot. Language is identified separately at runtime. |

## How a call works

The simulator starts with ten bookings for tomorrow in Pune, three technicians and four waiting customers. All data is synthetic. No phone calls are placed.

1. [Calling](calling.py) records **1** to confirm, **2** to cancel or **3** to reschedule. A wrong key or silence keeps the slot for one retry.
2. [Details](language.py) uses a LangChain prompt and a Pydantic parser to extract the problem, landmark and time. A deterministic parser handles malformed model output. For questions, it retrieves a matching [FAQ or price entry](data/faq.json) and accepts generated text only if it matches the approved quote. The ₹299 inspection fee cannot answer a question about the total repair cost.
3. [Decision](workflow.py) routes unclear answers, opt-outs and safety issues to a human. [Reservation](storage.py) checks actual capacity under a database lock. [LangGraph](workflow.py) carries the same state between steps.

![VoiceOps agent and scheduling flow](docs/flow.svg)

## Try the app

The hosted version plays recorded mock outcomes, with actual timings from the local graph. It is read-only. Record speech, change replies, commit visits, rerun drills and resolve cases in the local application. Use synthetic data only. The local service stores submitted transcripts in two databases.

### Local features

- **Voice studio** accepts short recordings and typed responses in English, Hindi, Marathi and Hinglish. It starts an isolated shift for every call. Inspect the transcript before submitting. Browser speech synthesis reads the result if an appropriate voice is installed. This is turn-based, with a manual confirmation step.
- **Agent execution** streams start and completion messages as NDJSON from LangGraph. Each expandable node shows the measured duration and structured I/O. Recording, network overhead and the final outbox flush are outside the node timings.
- **Dispatch and Inbox** keep the shared demonstration schedule. For a move, available technicians are ranked by straight-line distance from the last earlier booked location, with a mock base as fallback. Visits have preassigned zones. A free-text landmark is recorded for dispatch, never treated as a verified GPS coordinate.
- **Failure lab** exercises six independent cases using new SQL shifts. The audit pause skips one flush. The recovery test also injects a MongoDB write failure. The race uses two concurrent callers. A duplicate uses the same event ID.
- **Evaluation** displays [120 synthetic regression examples](static/benchmark.json). Run `python benchmark.py` to regenerate with your configured model. The benchmark uses text only. The measured outcomes evaluate the combined decision policy and model, including validation and fallback. There is no claim of field accuracy on unseen speakers. The local benchmark uses no billed inference API. Latency varies by host.
- The [recorded demonstration](docs/demo.json) includes the six failure drills and the voice studio example.

## Run locally

Use Python 3.12, Docker Compose and an empty demo database. The app runs on the host. PostgreSQL and MongoDB listen only on loopback. The credentials in Compose are for this disposable local installation.

~~~sh
docker compose up -d --wait
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL=postgresql://visitops:local-demo-only@127.0.0.1:55473/visitops
export MONGO_URI=mongodb://127.0.0.1:27397
~~~

For a quick text-only run, start the server now. This mode uses the rule-based parser and requires no API keys or model downloads.

~~~sh
python -m uvicorn app:app --host 127.0.0.1 --port 8742
~~~

Open [Dispatch](http://127.0.0.1:8742) and try **New simulation**. To reproduce the model-backed workflow, stop the server with Ctrl+C and continue below.

### Enable the local model and microphone

The demonstrated configuration uses Qwen2.5 1.5B Instruct in 4-bit on Apple Silicon. Start it in a second terminal. The first launch downloads weights. Use a separate environment so MLX dependencies remain isolated.

~~~sh
python3.12 -m venv .venv-mlx
.venv-mlx/bin/pip install mlx-lm==0.32.2
.venv-mlx/bin/mlx_lm.server --model mlx-community/Qwen2.5-1.5B-Instruct-4bit --host 127.0.0.1 --port 18533
~~~

In the original terminal, set the model variables and start the dashboard.

~~~sh
# Download a multilingual Whisper model once for local voice recording.
python -c 'from faster_whisper.utils import download_model; download_model("small", output_dir=".whisper")'
export WHISPER_PATH="$PWD/.whisper"
export VISITOPS_MODEL=default_model
export VISITOPS_BASE_URL=http://127.0.0.1:18533/v1
python -m uvicorn app:app --host 127.0.0.1 --port 8742
~~~

Open [Dispatch](http://127.0.0.1:8742) or the [API explorer](http://127.0.0.1:8742/docs). Other platforms can use an OpenAI-compatible chat endpoint with its own model name, base URL and VISITOPS_MODEL_KEY. Omit VISITOPS_MODEL to run the deterministic rules alone. Model or parsing failures are labelled in the call details. Variables are read from the process environment. The example file is a reference and is never loaded automatically.

### Optional Gemini transcription

The server accepts a server-side GEMINI_API_KEY and an optional GEMINI_AUDIO_MODEL override. When a key is configured, the studio offers an unchecked Gemini option. Checking it sends that clip to Google after conversion to mono WAV. API usage can incur charges. No credential belongs in Git, browser storage or the hosted demo. Backend contract tests use a stub. The local benchmark uses Qwen and no Gemini calls.

## Demo path

1. Open Dispatch and select **New simulation**. Click Dev Nair to process the Hindi example. Use **Listen to prompt** where the browser supports speech synthesis. Dispatch uses typed text and simulated keypad choices. For the microphone, use Voice studio.
2. Run the remaining calls. Select Riya to inspect the 14:00 → 16:00 move, Tara for a sourced UPI answer and Arjun for an urgent review. The default run produces nine ready visits, two held visits and two refills. Ready visits include both refills. Eleven occupied cells leave one opening.
3. In **Call log**, inspect the original events. In **Scenarios**, run all eight cases or select any case separately. Each gets a fresh database shift. For full slots use the first customer's request for 11:00. Two failed contact attempts send the booking to a person.
4. In **Databases**, inspect the SQL results, the MongoDB handoff filter and a saved document. An operator can use the attention queue to record a verified offline resolution. A cancellation releases a hold and fills it when someone is waiting.

## Persistence and safeguards

[Schema](schema.sql) · [Tomorrow by technician](schedule.sql) · [Approved FAQ and pricing](data/faq.json)

I use PostgreSQL for customers, technicians and visits because their identifiers and relationships must stay consistent. Waiting order, call responses and the final schedule change together. Keeping them in one transaction prevents a cancelled visit or a failed move from leaving a partial update. A shift represents an isolated simulated service day. A row lock serializes decisions within a shift. The schedule key (shift, tech, slot) and unique (shift, customer) protect capacity and prevent a customer occupying two slots. Replaying the same event ID and request reuses the original decision. A changed request with the same ID is rejected.

I keep the transcript, extracted JSON, FAQ source and decision log together in MongoDB. Each call has a different sequence of turns and optional fields. A single document lets the operator inspect the evidence behind a handoff without joining a table for each step. A JSONB copy in the response row is the durable outbox. MongoDB uses the event ID as its document ID. Retry runs on startup, after decisions and when the database view refreshes. The query below returns historical handoff events, including those since resolved. The board shows only open work.

~~~javascript
db.getSiblingDB("voiceops").calls.find(
  {handoff: true}, {customer: 1, reason: 1, transcript: 1, details: 1}
)
~~~

## Tests and traces

~~~sh
python -m pytest -q
python evidence.py
~~~

The test suite requires both databases. It creates isolated synthetic days and includes contention, uniqueness enforcement, replay, MongoDB failure, API checks, clock ambiguity and the JSONL schema. The evidence command regenerates the saved run, scenario table and database walkthrough from fresh data. No training is performed.

For private LangSmith tracing set LANGSMITH_API_KEY or point VISITOPS_KEY_FILE at a private text file. Set LANGSMITH_ENDPOINT, LANGSMITH_AGENT_ID and LANGSMITH_AGENT_ENVIRONMENT for your own workspace, plus VISITOPS_PROJECT_ID for verification. Use only mock data. The web app runs without tracing when no key is configured.

~~~sh
python final_traces.py
python verify_tracing.py SUCCESS_UUID FAILURE_UUID
~~~

The first command prints the two run IDs. The success moves a booking, answers a payment question and promotes the queue. The second injects a scheduling timeout before commit. The verification command retrieves the runs and checks their statuses. Running the verifier without IDs creates separate keypad smoke tests.

## Boundaries

This is a local single-operator simulation. Use mock inputs only. The HTTP service has no user authentication. Waiting customers are assumed available for any slot. Time windows have fixed capacity and no travel model. The clock parser supports explicit numeric times. Safety and opt-out detection use phrase rules and can miss novel wording. The suppression flag applies to the mock visit in its own shift. A new simulation starts independent data. The proposed platform integration describes consent, signed callbacks and operator controls for a live deployment.

Stop the app with Ctrl+C and run `docker compose stop` to keep the database volumes.
