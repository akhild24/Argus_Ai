# Udaan | Multilingual AI learning

Udaan helps students learn a topic in English, Hindi or Hinglish, try a quiz and find related workshops near them. If an explanation doesn't click, **Still Confused?** asks for a different way to teach the same idea.

**Team Argus** · Top 10 nationally at Udbhav 2026 among 275+ teams · Built and deployed on AWS EC2 in under 24 hours

[Try the live demo](http://13.211.143.212/) · [Quiz failover tests](#quiz-failover-tests) · [Explore the backend](Udaan/main.py) · [Run locally](#run-locally)

> The temporary demo uses HTTP. Use fictional details only. Never enter personal information or a password you use elsewhere.

## Try a lesson

1. Choose **Hinglish** and set your level to **Beginner**.
2. Ask `Python mein for loop aur while loop mein kya difference hai?`
3. Select **Still Confused?** to try a different explanation.
4. Take a quiz on loops and review the explanation for the correct answer.
5. Explore workshops and events related to your subject and city.

## What we built

- **Personalised lessons** use the student's level, language and preferred learning style.
- **Adaptive quizzes** generate multiple-choice questions for the selected topic and level.
- **Progress tracking** records quiz progress across sessions.
- **Local opportunities** connect topics with nearby workshops, hackathons and seminars.

## Engineering challenges

### Keeping quizzes available when Gemini failed

During the hackathon, Gemini quota errors interrupted quiz generation. We built a configurable three-model failover chain in the [FastAPI backend](Udaan/main.py).

The backend tries the primary model first. A timeout, an HTTP 429 response or an empty generation can trigger a switch to a backup. When all three models fail, the quiz endpoint returns a local template so the learner can continue. Templates are less specific to the topic, so the response includes `source` and `model` to distinguish them from AI-generated questions.

### Quiz failover tests

**6 of 6 offline tests passed.** The [test suite](Udaan/test_quiz_failover.py) calls the quiz handler with simulated HTTP responses. It checks which models were called, whether the handler stopped after a successful response and whether the returned quiz identified its source correctly.

| Simulated condition | Verified behaviour |
| --- | --- |
| Primary model succeeds | Returns the quiz after one call |
| Primary model returns HTTP 429 | First backup supplies the quiz |
| First two models return HTTP 429 | Second backup supplies the quiz |
| All three models return HTTP 429 | Returns a local template marked `source="fallback"` |
| Primary model times out | First backup supplies the quiz |
| Primary model returns empty text | First backup supplies the quiz |

Run the tests from the repository root with the backend Python dependencies installed.

```bash
cd Udaan
python test_quiz_failover.py -v
```

The test where all three models fail logs `Gemini unavailable after failover`. The test passes when the handler returns a valid, clearly labelled fallback quiz. The suite uses no live Gemini calls or database connections. It measures routing behaviour only. It cannot establish production uptime, live response times or quiz quality.

### Fixing the wrong language in quizzes

The frontend sent `Hindi` and `Hinglish`, while the backend checked for `hindi` and `hinglish`. Both requests could silently fall back to English. We normalised the language value before selecting the [prompt instructions](Udaan/prompts.py).

The following check covers six language inputs. Run it in a Python shell from the `Udaan/` directory. It checks the prompt text without calling Gemini.

```python
from prompts import get_quiz_prompt

rules = {
    "English": "write in English",
    "Hindi": "write in Hindi Devanagari",
    "Hinglish": "write in Hinglish",
}

for language, rule in rules.items():
    for value in (language, language.lower()):
        prompt = get_quiz_prompt("Python loops", "beginner", value)
        assert rule in prompt, value

print("All 6 language checks passed.")
```

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite, Tailwind CSS |
| Backend | Python, FastAPI, HTTPX |
| Content generation | Gemini API |
| Database | MongoDB Atlas |
| Deployment | Docker Compose, AWS EC2 |

## Run locally

You need Git, Docker with Compose, a MongoDB connection and a Gemini API key for live generation.

```bash
git clone https://github.com/akhild24/Argus_Ai.git
cd Argus_Ai
cp Udaan/.env.example Udaan/.env
```

Fill in the settings in `Udaan/.env`. Set `GEMINI_MODELS` to the comma-separated model IDs available to your project, in the order you want to try them. Keep credentials out of version control.

Start the services from the repository root.

```bash
docker compose up --build -d
docker compose ps
```

Open the frontend using the host port shown by `docker compose ps`. To stop the services, run `docker compose down`.

## Team Argus

| Member | Contribution |
| --- | --- |
| Akhil Dwivedi | FastAPI backend, MongoDB integration, Gemini failover, Docker and AWS EC2 deployment |
| Hrishit Nagar | AI integration and prompt engineering |
| Pranjali Dangi | Research and documentation |
| Pranjal Mourya | Frontend and UI/UX |
