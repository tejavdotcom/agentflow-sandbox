# BEACON - Figma Fidelity Demo

An interactive Incident Command Center based on the three editable screens in
[the Beacon Figma design](https://www.figma.com/design/6JYxShgQMIdgjWdDBGunRN?node-id=0-1).
The fourth Figma frame documents tokens and components; it is not an application screen.

## Run

With Python 3.11 or newer, from this directory:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8761
```

Open `http://127.0.0.1:8761`. API documentation is at `/docs`.
In the original AgentFlow workspace, the VS Code task **Beacon Figma demo preview**
starts this preview without disturbing the earlier demo on port 8760.

## Demo

1. Review the dashboard and combine severity/status filters.
2. Open checkout latency, change the responder/status and save.
3. Complete or add a recovery task; counts and progress reflect actual API data.
4. Return to Mission Control and declare an incident. Empty titles show inline validation.

The desktop reference viewport is 1440 x 1000. Layout adapts to smaller viewports.
The UI uses HTML, CSS and decorative SVG, not flattened Figma screenshots.
Inter is bundled locally under the SIL Open Font License in `app/static/Inter-OFL.txt`;
there are no runtime CDN dependencies.

## Tests and limitations

```powershell
python -m pip install pytest httpx
python -m pytest -q -p no:cacheprovider
```

API tests create their own records and do not assume seed counts or IDs.
Browser visual/interaction review is separate from the Python acceptance suite.
The initial AgentFlow draft required manual implementation and test corrections;
the finished app should not be represented as an untouched autonomous result.
All records are demo data held in memory: browser reload preserves them, server
restart resets them. There is no authentication, database or production monitoring.
The GitHub pull request must remain unmerged until explicitly approved by a human.
