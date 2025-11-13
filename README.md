not modularized (14.05.25 before final review)

# Face Recognition Based Attendance Management System

A web-based attendance management system that uses face recognition to mark attendance.

## Features

- Face recognition-based attendance marking
- Student registration with face capture
- Mark in/out functionality
- Attendance records tracking
- Student management

## Project Structure

```
src/
├── frontend/
│   └── templates/
│       └── index.html
├── backend/
│   ├── config/
│   │   └── config.py
│   ├── models/
│   │   └── database.py
│   ├── routes/
│   │   ├── attendance.py
│   │   └── students.py
│   ├── utils/
│   │   └── face_recognition.py
│   └── app.py
├── requirements.txt
└── README.md
```

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
python src/backend/app.py
```

3. Open your browser and navigate to:
```
http://localhost:5000
```

## Usage

1. Register students:
   - Click "Register User"
   - Enter name and capture face
   - Submit registration

2. Mark attendance:
   - Click "Start Camera"
   - Use "Mark In" to mark arrival
   - Use "Mark Out" to mark departure

3. View records:
   - Attendance records are displayed in real-time
   - Student list shows all registered users

## Requirements

- Python 3.7+
- Webcam
- Modern web browser

## Prerequisites

- Python 3.7 or higher
- Webcam
- Internet connection (for first-time model downloads)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd <repository-name>
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Download the YOLOv8 face detection model:
```bash
# The model will be automatically downloaded when you first run the application
```

## How it Works

1. **Student Registration**:
   - Capture student's face using webcam
   - Store face embedding in database
   - Associate with student name

2. **Attendance Marking**:
   - Detect face in real-time
   - Compare with registered faces
   - Mark attendance if match is found
   - Store attendance record in database

## Notes

- Make sure you have good lighting for accurate face recognition
- The system requires a clear view of the face
- First-time use will download necessary models automatically

## Troubleshooting

If you encounter any issues:

1. Make sure all dependencies are installed correctly
2. Check if your webcam is working properly
3. Ensure you have sufficient lighting
4. Verify that the models are downloaded correctly

## License

This project is licensed under the MIT License - see the LICENSE file for details. 