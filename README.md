# Rasa Webchat & Live Agent Handoff Framework  
**Repository:** rasa_multi_project 
**Client:** CFSD001 ## client-id example  
**Version:** 1.0.0  
**Author:** CFSD_CLOUDFORCE  

---

## 📘 Overview

The **Rasa Webchat & Live Agent Handoff Framework** is a multi-client conversational AI solution designed to provide intelligent chat automation, dynamic form handling, and seamless handoff between chatbot and human live agents.  
Built on **Rasa Open Source**, it integrates with **PostgreSQL** for persistent data management and a **Central Gateway** for live agent workflow orchestration.

This framework enables enterprises to serve multiple clients from a single instance, ensuring strict tenant data isolation, configurable workflows, and scalable performance.

---

## 📑 Table of Contents
1. [Key Features](#key-features)  
2. [System Architecture](#system-architecture)  
3. [Technology Stack](#technology-stack)  
4. [Environment Setup](#environment-setup)  
5. [Project Structure](#project-structure)  
6. [Usage](#usage)  
7. [Security Notes](#security-notes)  
8. [License](#license)

---

## 🚀 Key Features

- **Multi-Client (Tenant) Support**  
  Each client runs in complete isolation using dedicated database schemas.

- **Dynamic Context Identification**  
  Extracts `client_id` from a structured `sender_id` format (`{client_id}:{channel}:{user_id}`).

- **Advanced Form Handling**  
  Handles complex forms (demo requests, support tickets, pricing lookups) dynamically per client.

- **Live Agent Handoff & Return**  
  Seamless transfer between bot and human agents through a Central Gateway API.

- **Persistent Storage (PostgreSQL)**  
  All conversation data, configurations, and form submissions are stored safely per client schema.

- **Session Persistence (Redis)**  
  Tracks conversation context and ensures continuity across sessions.

- **Custom Connector**  
  A dedicated webhook manages two-way communication with external systems (e.g., live agent UI).

---

## 🏗️ System Architecture

                      +----------------------+
                      |   Webchat Widget     |
                      | (React / WebSocket)  |
                      +----------+-----------+
                                 |
                                 v
                     +-----------+------------+
                     |     Rasa NLU & Core    |
                     |  (Intent & Dialogue)   |
                     +-----------+------------+
                                 |
               +-----------------+----------------+
               |                                  |
               v                                  v
      +--------+--------+              +----------+---------+
      |  Action Server   |              |  Redis (Tracker)  |
      | (Business Logic) |              | Session Persistence|
      +--------+--------+              +----------+---------+
               |
               v
 +-------------+--------------+
 |  PostgreSQL (Multi-schema) |
 |  client_id-based isolation |
 +-------------+--------------+
               |
               v
 +-------------+--------------+
 | Central Gateway (API Layer)|
 | Live Agent Handoff Mgmt    |
 +-----------------------------+



**Flow Summary:**
1. A user message arrives from the webchat widget with a structured `sender_id`.  
2. Rasa NLU identifies the intent and triggers dialogue actions.  
3. Custom actions access the appropriate PostgreSQL schema using the extracted `client_id`.  
4. If escalation is required, the action server calls the Central Gateway for live agent handoff.  
5. Redis ensures ongoing conversation context persistence.

---

## ⚙️ Technology Stack

| Component | Technology |
|------------|-------------|
| **Conversational AI** | Rasa Open Source (v3.6.21) |
| **Programming Language** | Python 3.10+ |
| **Database** | PostgreSQL 12+ |
| **Session Store** | Redis |
| **Web Frontend** | React (Webchat Widget) |
| **Core Libraries** | `rasa-sdk`, `psycopg2-binary`, `httpx`, `python-dotenv` |

---

## 🧩 Environment Setup

### 1. Prerequisites
Ensure the following are installed:
- Python 3.10+  
- PostgreSQL 12+  
- Redis (latest stable)  
- Rasa CLI v3.6.21  

### 2. Clone the Repository
```bash
git clone <your-repository-url>
cd rasa_documentation_report



## [CREATE VIRTUAL ENVIORONMENT]

python -m venv .venv
source .venv/bin/activate        # For Linux/macOS
# OR
.venv\Scripts\activate           # For Windows


## [Install Dependencies]

pip install -r requirements.txt


## [Configure Environment Variables]

Create a .env file in the root directory:
CENTRAL_GATEWAY_URL=http://localhost:8000
DB_HOST=localhost
DB_PORT=5432
DB_NAME=bot_db_cfsd
DB_USER=cfsd_cloudforce
DB_PASS=cfsd_cloudforce
REDIS_PASSWORD=StrongPassword123!


## TRAIN THE MODEL
 rasa train --domain domain/


Start Servers

Rasa Server (Core + NLU):
rasa run --enable-api --cors "*" --connector rest --debug

Action Server (Custom Logic):
rasa run actions --port 5055



📂 Project Structure
rasa_documentation_report/
│
├── actions/                   # Custom Python actions
│   ├── actions.py
│   └── validators.py
│
├── data/                      # NLU training data (intents, entities)
│   ├── nlu.yml
│   ├── rules.yml
│   └── stories.yml
│
├── domain/                    # Domain configuration (slots, forms, responses)
│   └── domain.yml
│
├── config.yml                 # NLU pipeline & policies
├── credentials.yml            # Channel configurations
├── endpoints.yml              # Action server and tracker configuration
├── requirements.txt
├── .env                       # Environment variables
└── README.md




💬 Usage Notes

Ensure PostgreSQL schemas are properly configured for each client (e.g., client_cfsd003_demo_requests).

Use a structured sender_id format:

{client_id}:{channel}:{user_id}
Example: CFSD001:webchat:user_123


The system auto-detects client context from this identifier and connects to the correct schema.

Live agent handoff is managed via the Central Gateway API, ensuring complete session lifecycle tracking.

🔐 Security Notes

Validate all user inputs with form validators to prevent injection attacks.

Sanitize database queries using psycopg2.sql.Identifier.

Encrypt sensitive API credentials (e.g., tokens in channel_credentials table).

Always run production instances over HTTPS.
