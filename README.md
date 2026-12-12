# Agentic AI-Based Smart Home Automation

An intelligent smart home automation and personal assistance simulator combining Human Activity Recognition, Machine Learning, Agentic AI, and virtual IoT devices.

## Current Progress

### Completed
- UCI-HAR dataset integration
- Random Forest activity classification
- Model evaluation
- Trained model saved using Joblib
- Activity prediction module
- Activity prediction testing script
- Six virtual devices and rule-based home automation
- Streamlit dashboard to control the virtual devices and test sensor rules
- Repeatable UCI-HAR activity demo with automatic virtual-device updates
- Activity-based modes preserve the door lock state; explicit REST/AWAY modes can lock it
- SQLite history for predictions and every actual device-state change
- Gemini and Ollama chat for home state, activity history, individual device
  controls, and confirmed mode and door-unlock requests
- Open-Meteo current weather and air-quality information for Seoul

### Upcoming
- Persist virtual-device state across app sessions
- Allow the weather location to be configured instead of fixed to Seoul
- Use activity, weather, and air-quality context for recommendations
- Evaluate confidence calibration before considering automatic activity actions

## Technology Stack

- Python
- Scikit-learn
- Pandas and NumPy
- Google Gemini API
- Streamlit
- SQLite

## Project Structure

```text
smart-home-ai-iot/
├── src/
│   ├── ai/
│   │   └── dashboard_agent.py
│   ├── automation/
│   │   └── home_automation.py
│   ├── devices/
│   ├── storage/
│   │   └── activity_store.py
│   ├── ui/
│   │   └── app.py
│   ├── utils/
│   │   └── predict_activity.py
│   └── virtual_iot.py
├── models/
│   └── activity_model.pkl
├── notebooks/
├── tests/
├── test_prediction.py
├── requirements.txt
└── README.md
```

## Dataset

UCI Human Activity Recognition Using Smartphones:

https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones

Download and extract the dataset as `dataset/UCI HAR/`. Its `test/` directory
must include `X_test.txt` and `y_test.txt`.

## Activity Automation Policy

The dashboard's **Human activity recognition demo** replays a fixed sequence
of UCI-HAR samples at a configurable interval (one second by default). The
sequence repeats selected samples to hold each activity for several steps and
always follows the same order: `WALKING` ×4, `SITTING` ×5, `LAYING` ×7,
`SITTING` ×2, `STANDING` ×3, then `WALKING_DOWNSTAIRS` ×7. A home mode is
applied after three consecutive matching predictions. Sustained
`WALKING_DOWNSTAIRS` pauses the demo and asks for confirmation before setting
`AWAY`, turning off devices, and locking the door. If declined, the demo
continues without repeating the prompt during that same activity streak. Each
prediction, dataset label, confidence, and automation outcome is saved to
**Recent activity history**; actual device-state changes are recorded as
**Activity demo** actions. Set the sample interval from 1 to 60 seconds, pause
and resume at the current position, or restart the scripted sequence. The demo
stops after all scripted samples have played. Recent activity history and
**Past Actions** are collapsed by default and can be expanded when needed.

If the demo is running when an action needs approval, it pauses at its current
position and resumes after the action is confirmed or canceled. This includes
the demo's `AWAY` prompt, assistant mode changes, and door-unlock requests. A
demo that was already paused stays paused.

After every four consecutive `SITTING` or `LAYING` predictions, the **AI
Assistant** section shows a sedentary reminder with an **OK** button to dismiss
it, and saves it for the assistant to review. The count combines both
activities, resets after a non-sedentary prediction, and repeats at eight,
twelve, and so on. This reminder currently applies to the scripted demo, not
to live sensor data.

The current activity-to-mode mapping is:

- Walking, walking upstairs, and standing → `ACTIVE`
- Sustained walking downstairs → asks for confirmation before `AWAY`
- Sitting → `RELAX`
- Laying → `REST`

Activity-based `ACTIVE`, `RELAX`, and `REST` changes preserve the current
door-lock state. Confirming an `AWAY` mode locks it. No confidence threshold is
applied in this demonstration. It is not intended for unattended use with real
devices; evaluate confidence calibration and add appropriate safeguards before
enabling automatic control in a live home.

## Activity History

Activity predictions and automation outcomes from the demo are stored locally
in `smart_home.db`. The dashboard displays recent predictions and a **Past
Actions** timeline. It records actual changes from the demo, manual controls,
home modes, and sensor rules, including each device's previous and new state.
No-op controls are not included. SQLite is included with Python, and the
database file is ignored by Git. Set
`SMART_HOME_DB_PATH` to use a different local database path. The current virtual
device state is kept in the Streamlit session and resets when that session ends.

## AI Assistant: Gemini or Ollama

Below the device controls, the assistant defaults to **Ollama (local)**
with `qwen2.5:3b`, so no API key or internet connection is needed for chat.
Keep Ollama running locally. You can choose Gemini instead, using a key
entered for the current session or `GEMINI_API_KEY` from the environment; the
key is not written to disk or SQLite. Gemini uses `gemini-3.5-flash-lite` by
default; set `GEMINI_MODEL` to another model available to your API key if
needed.

To run the assistant locally without a Gemini API key, install [Ollama](https://ollama.com/download)
and download the default model:

```bash
ollama pull qwen2.5:3b
```

Keep the Ollama service running while using the dashboard. If it is not already
running as a service, start it in a separate terminal with:

```bash
ollama serve
```

Then select **Ollama (local)** below the device controls and connect. The
model is about 1.9 GB to download; inference runs on your computer, with
performance depending on its hardware. The app expects Ollama at
`http://localhost:11434`; set `OLLAMA_HOST` to change the server URL or
`OLLAMA_MODEL` to use another locally downloaded model. Do not expose Ollama's
local API to the public internet.

Both providers can read device state and recent history, control the
living-room light, fan, air conditioner, curtains, and simulated temperature
and motion sensors, and run sensor rules. Explicit device-control requests
take effect immediately and are recorded in **Past Actions**. Home-mode
changes and door unlock requests require confirmation in the dashboard.
Weather and air-quality lookups require an internet connection.

The assistant can query activity predictions for a Seoul-local date range,
review recent sedentary reminders, and retrieve the current time in
`Asia/Seoul`.

For the Seoul test location, either assistant can retrieve current outdoor
temperature and air quality (US AQI, PM2.5, and PM10) from Open-Meteo. These
are model-based current estimates, not readings from the simulated indoor
sensors. The APIs require an internet connection but no additional API key:
[Weather Forecast API](https://open-meteo.com/en/docs) and
[Air Quality API](https://open-meteo.com/en/docs/air-quality-api).
When the user says they are heading out or going for a run, the assistant
proposes the `AWAY` mode and retrieves Seoul's current weather and air quality
in the same response. It reports the temperature, conditions, and air-quality
index, then asks the user to confirm `AWAY`. The mode is not applied until
confirmation.

## Run the Project

### Linux and macOS

Run these commands from a terminal in the project root:

```bash
python3 -m pip install -r requirements.txt
python3 test_prediction.py
PYTHONPATH=. python3 -m streamlit run src/ui/app.py
```

### Windows (PowerShell)

Run these commands from PowerShell in the project root:

```powershell
python -m pip install -r requirements.txt
python test_prediction.py
$env:PYTHONPATH = "."
python -m streamlit run src/ui/app.py
```

Before running the activity prediction test, download and extract UCI-HAR as
described in the [Dataset](#dataset) section. The dashboard still opens without
the dataset, but activity replay will be unavailable. To enable Gemini, enter
your API key in the assistant panel below the device controls; device controls
and the other dashboard features do not require it. The local SQLite database
is created automatically.

## Project Status

The virtual-device dashboard and its Gemini assistant are available. Activity
can be replayed from UCI-HAR data; no physical hardware or live home sensors
are used.