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

### Upcoming
- Virtual IoT device simulation
- Gemini AI agent integration
- Context-aware decision-making
- Weather API integration
- Personal assistant
- SQLite database
- Streamlit dashboard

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
├── models/
├── notebooks/
├── src/
│   └── predict_activity.py
├── test_prediction.py
├── requirements.txt
└── README.md
```

## Dataset

UCI Human Activity Recognition Using Smartphones:

https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones

Download and extract the dataset into the `dataset/` directory.

## Run the Project

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the activity prediction test:

```bash
python test_prediction.py
```

## Project Status

Currently under development. The next phase is virtual IoT device simulation and Gemini AI integration.