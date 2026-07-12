# 🚢 PARIS Compliance AI

> AI-powered maritime compliance platform that transforms Port State Control (PSC) inspection reports into structured compliance insights using Generative AI.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![React](https://img.shields.io/badge/React-19-61DAFB)
![MongoDB](https://img.shields.io/badge/MongoDB-Database-green)
![Claude AI](https://img.shields.io/badge/Claude-Sonnet%204.6-orange)
![License](https://img.shields.io/badge/License-MIT-blue)

---

# 📌 Overview

PARIS Compliance AI is an AI-powered web application designed to simplify maritime compliance management.

Commercial vessels undergo multiple inspections every year, generating lengthy PDF reports containing deficiencies, regulation references, inspector remarks, and corrective actions.

Instead of manually reviewing every report, compliance officers can simply upload a PDF and receive an AI-generated compliance analysis within seconds.

---

# ✨ Features

### 📄 AI PDF Analysis
- Upload Port State Control inspection reports
- Automatic PDF text extraction
- AI-powered deficiency detection
- Regulation identification
- Corrective action recommendations

---

### ⚠️ AI Risk Assessment

- Compliance Risk Score (0–100)
- Risk Categories
  - Low
  - Medium
  - High
  - Critical
- Detention Risk Prediction

---

### 🌍 Fleet Dashboard

- Live ship monitoring
- Risk distribution
- Fleet analytics
- Inspection trends
- Compliance overview

---

### 🤖 AI Maritime Assistant

Interactive AI chatbot capable of answering questions related to:

- SOLAS
- MARPOL
- ISM Code
- ISPS Code
- Paris MoU
- Tokyo MoU
- US Coast Guard Regulations

---

### 🚢 Ship Management

Each ship includes:

- Risk Gauge
- Certificates
- Inspection Reports
- Deficiency Timeline
- Evidence Photos

---

### 🔐 Authentication

- Email & Password Login
- Google Sign-In
- JWT Authentication
- Role-Based Access Control

Roles:

- Fleet Manager
- Compliance Officer
- Captain

---

### 📂 File Management

Supports uploading:

- PDF Reports
- Ship Certificates
- Inspection Evidence
- Images

---

## 🛠 Tech Stack

### Frontend

- React 19
- React Router
- Tailwind CSS
- CRACO
- Recharts
- React Simple Maps
- Axios
- Lucide Icons

---

### Backend

- FastAPI
- Python 3.11
- MongoDB
- Motor
- PyJWT
- bcrypt
- pypdf
- aiofiles
- httpx

---

### AI

- Claude Sonnet 4.6
- Emergent Integrations SDK

---

### Database

MongoDB Collections

- Users
- Ships
- Reports
- Files
- Chat Messages

---

# 🏗 System Architecture

```
                  React Frontend
                         │
                         │
                 REST API (Axios)
                         │
                         ▼
                  FastAPI Backend
                         │
      ┌──────────────────┼─────────────────┐
      │                  │                 │
      ▼                  ▼                 ▼
 Claude AI          MongoDB          File Storage
      │                  │                 │
      └──────────────┬───┴─────────────────┘
                     ▼
              Compliance Dashboard
```

---

# 🚀 Installation

## Clone Repository

```bash
git clone https://github.com/yourusername/paris-compliance-ai.git

cd paris-compliance-ai
```

---

# Backend Setup

```bash
cd backend

python -m venv .venv
```

Windows

```bash
.venv\Scripts\activate
```

Linux / macOS

```bash
source .venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/
```

Start Backend

```bash
uvicorn server:app --reload --port 8001
```

Backend URL

```
http://localhost:8001
```

---

# Frontend Setup

Open another terminal

```bash
cd frontend

npm install --legacy-peer-deps
```

Create `.env`

```env
REACT_APP_BACKEND_URL=http://localhost:8001
```

Run

```bash
npm start
```

Frontend URL

```
http://localhost:3000
```

---

# Screenshots

## Login Page

![Login](screenshots/login.png)

---

## Dashboard

![Dashboard](screenshots/dashboard.png)

---

## Ship Details

![Ship Details](screenshots/ships-details.png)

---

## Analytics

![Analytics](screenshots/analytics.png)

---

## AI Chatbot

![Chatbot](screenshots/chatbot.png)

---

# Project Workflow

```
Upload PDF

        │

        ▼

Extract Text

        │

        ▼

Claude AI Analysis

        │

        ▼

Generate Structured JSON

        │

        ▼

Risk Calculation

        │

        ▼

Dashboard Visualization

        │

        ▼

AI Chat & Recommendations
```

---

# Challenges Solved

✅ AI prompt engineering for structured JSON

✅ Google OAuth callback handling

✅ JWT authentication

✅ PDF text extraction

✅ MongoDB ObjectId serialization

✅ File upload validation

✅ Risk scoring engine

---

# Future Improvements

- OCR support for scanned PDFs
- AWS S3 integration
- Cloudinary support
- Notification system
- Email alerts
- Mobile application
- Fleet-wide predictive analytics

---

# Project Structure

```
paris-compliance-ai/

│

├── backend/

│   ├── server.py

│   ├── requirements.txt

│   ├── uploads/

│   └── .env

│

├── frontend/

│   ├── src/

│   ├── public/

│   ├── package.json

│   └── .env

│

├── memory/

├── README.md

└── design_guidelines.json
```

---

# Skills Demonstrated

- Full Stack Development
- React Development
- FastAPI
- REST APIs
- MongoDB
- JWT Authentication
- Google OAuth
- AI Integration
- Prompt Engineering
- PDF Processing
- Data Visualization
- File Management
- Responsive UI Design

---

# Author

**Gunjan Chandnani**

B.Tech Information Technology

Full Stack Developer | AI Enthusiast

GitHub: https://github.com/gunjan-chandnani

LinkedIn: https://www.linkedin.com/in/gunjan-chandnani-083464284/

---

# License

This project is developed for educational, portfolio, and demonstration purposes.