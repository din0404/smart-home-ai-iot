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
- Gemini CLI assistant with controlled home-state, mode, and activity tools
- Streamlit dashboard to control the virtual devices and test sensor rules
- UCI-HAR sample replay with prediction and confirmed activity automation
- Activity-based modes preserve the door lock state; explicit REST/AWAY modes can lock it
- SQLite history for predictions and every actual device-state change
- Gemini chat in Streamlit for home state, activity history, individual device
  controls, and confirmed mode and door-unlock requests

### Upcoming
- Evaluate confidence calibration before considering automatic activity actions
- Add context-aware decisions using activity and environmental sensor readings
- Weather API integration
- Include weather data in context-aware decisions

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
│   │   ├── agent.py
│   │   ├── dashboard_agent.py
│   │   └── run.py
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
`SMART_HOME_DB_PATH` to use a different local database path.

## Gemini Dashboard Assistant

The Streamlit sidebar accepts a Gemini API key as password input, or uses
`GEMINI_API_KEY` from the environment. The key stays in the app session and is
not written to disk or SQLite. The assistant can read device state and recent
history, control the living-room light, fan, air conditioner, curtains, and
simulated temperature and motion sensors, and run the sensor rules. Explicit
device-control requests take effect immediately and are recorded in **Past
Actions**. Home-mode changes and door unlock requests require confirmation in
the dashboard, matching the existing manual controls.

## Run the Project

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the activity prediction test:

```bash
python test_prediction.py
```

The Streamlit dashboard can replay a test sample, show the model prediction
and confidence, and apply the matching home-automation rule after confirmation.

Run the Gemini smart-home assistant from the project root:

```bash
python -m src.ai.run
```

The program prompts for `GEMINI_API_KEY` with hidden input when the environment
variable is not set. It uses `gemini-3.5-flash-lite` by default for lower
latency; set `GEMINI_MODEL` to another model available to your API key if
needed.

Run the virtual device control panel from the project root:

```bash
PYTHONPATH=. streamlit run src/ui/app.py
```

## Project Status

The first virtual-device dashboard and Gemini command-line assistant are
available. Activity can be replayed from UCI-HAR data; no hardware or live
sensor feed is used.