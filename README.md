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
- UCI-HAR sample replay with prediction and confirmed activity automation
- Activity-based modes preserve the door lock state; explicit REST/AWAY modes can lock it
- SQLite history for predictions and every actual device-state change
- Gemini chat in Streamlit for home state, activity history, individual device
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

The dashboard replays a selected UCI-HAR test sample and displays the predicted
activity, its dataset label, and the model confidence. These values are
informational: devices change only after the user selects **Apply activity
automation**.

The current activity-to-mode mapping is:

- Walking, walking upstairs/downstairs, and standing → `ACTIVE`
- Sitting → `RELAX`
- Laying → `REST`

Activity-based changes preserve the current door-lock state. Selecting the
`REST` or `AWAY` home mode directly still locks the door. No automatic
confidence threshold is defined; the confidence must be evaluated before
considering unattended actions.

## Activity History

Activity predictions and confirmed automation outcomes are stored locally in
`smart_home.db`. The dashboard displays recent activity predictions and a
**Past Actions** timeline. It records actual changes from manual controls,
home modes, sensor rules, and confirmed activity automation, including each
device's previous and new state. No-op controls are not included. SQLite is
included with Python, and the database file is ignored by Git. Set
`SMART_HOME_DB_PATH` to use a different local database path. The current virtual
device state is kept in the Streamlit session and resets when that session ends.

## AI Assistant: Gemini or Ollama

At the bottom of the dashboard, choose a provider. Gemini uses a key entered
for the current session or `GEMINI_API_KEY` from the environment; the key is
not written to disk or SQLite. Gemini uses `gemini-3.5-flash-lite` by default;
set `GEMINI_MODEL` to another model available to your API key if needed.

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

Then select **Ollama (local)** at the bottom of the dashboard and connect. The
model is about 1.9 GB to download; inference runs on your computer, with
performance depending on its hardware. The app expects Ollama at
`http://localhost:11434`; set `OLLAMA_HOST` to change the server URL or
`OLLAMA_MODEL` to use another locally downloaded model. Do not expose Ollama's
local API to the public internet.

Both providers can read device state and recent history, control the
living-room light, fan, air conditioner, curtains, and simulated temperature
and motion sensors, and run sensor rules. Explicit device-control requests
take effect immediately and are recorded in **Past Actions**. Home-mode
changes and door unlock requests require confirmation in the dashboard,
matching the existing manual controls. Weather and air-quality lookups use
Open-Meteo and therefore still require an internet connection.

For the Seoul test location, either assistant can retrieve current outdoor
temperature and air quality (US AQI, PM2.5, and PM10) from Open-Meteo. These
are model-based current estimates, not readings from the simulated indoor
sensors. The APIs require an internet connection but no additional API key:
[Weather Forecast API](https://open-meteo.com/en/docs) and
[Air Quality API](https://open-meteo.com/en/docs/air-quality-api).
When the user says they are heading out or going for a run, the assistant
proposes the `AWAY` mode and offers to check Seoul's weather or air quality.
The user can ask for those conditions while the mode proposal is awaiting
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
your API key at the bottom of the dashboard after it opens; device controls
and the other dashboard features do not require it. The local SQLite database
is created automatically.

## Project Status

The virtual-device dashboard and its Gemini assistant are available. Activity
can be replayed from UCI-HAR data; no physical hardware or live home sensors
are used.