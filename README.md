# PawPal+ - Integrated Scheduling Agent

## Overview
**PawPal+**, is a Streamlit app that helps a pet owner plan care tasks for their pet.

The original version featured owner, pet, and task creation. It generated schedules with conflict resolution given constraints specified by the user. 

The latest version adds the capability to interprets constraints and supports streamlined task generation using natural language parsing. This enables users to create new tasks by describing them add in plain language.

## Features
- Priority-based scheduling
- Preferred time scheduling
- Weekly plan generation
- Daily recurrence
- Weekly recurrence
- Conflict detection
- Chronological sorting
- Filtering
- Natural language parsing

## 📸 Demo
This demo is ~1 minute, featuring:
1. Owner and Pet creation
2. Manually adding a task
3. Natural language task creation: successfully adding a parsed task, generating a schedule, and discarding a parsed task
<img width="1234" height="908" alt="PawPal_IntegratedSchedulingAgent" src="https://github.com/user-attachments/assets/7f67e7ab-2959-4e92-a94f-55081a7c16ad" />

## Architecture Overview
<img width="500" alt="Natural Language Task-2026-04-29-044230" src="https://github.com/user-attachments/assets/51b282b8-b394-49df-99b0-d9207593a506" />

The system consists of 3 core components: UI, NL Parser Agent, and Core System.

The human is in the loop of decisions made in each component, giving them the ability to intercept interpretations of the NL Parser Agent and control what changes are approved prior to being passed the the Core System.

This allows the system to always consults human oversight and evaluation prior to making changes by design, increasing reliability.

## Getting started

### Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Sample Interactions
### 1. Successfully adding a walk for 1 hour
<img width="500" alt="successful_duration" src="https://github.com/user-attachments/assets/8f1ff39d-9b9a-4997-ae1c-bedcf92b6199" />

### 2. Successfully adding a vet appointment as a high priority task
<img width="502" alt="vet_appointment" src="https://github.com/user-attachments/assets/b564a170-54ce-48d7-835a-92ff7dc905e5" />  

### 3. The generated schedule
<img width="507" alt="Schedule" src="https://github.com/user-attachments/assets/832a7b3e-038b-4f80-bb70-f81983c5e3a0" />  

## Design Decisions
### Parsing Strategy
The NL Parser attempts to parse using AI first to handle nuance and only falls back on a regex if the call fails.    
**Tradeoffs:**
1. Longer wait times upon the first call to the AI to parse user input
2. Additional delays for simpler calls with few keywords that a regex may handle more efficiently

### Determining Priority
The priority of tasks is determined by a hash table to allows the covered keywords to always reliably map to the specified priority.  
  **Tradeoffs:**
- Incorrect interpretations due to utilizing a hardcoded approach, which the parser often falls back on when the AI fails due to sometimes failing to handle more complex context
- Ex. Attending surgery and canceling a vet appointment shouldn't have the same priority, but both are classified as high priority for the surgery and vet keywords. 

## Testing Summary
The NL parser worked when fed prompts that followed expected formats or hit specified keywords. It failed when prompts strayed from these formats.

Duration expects numerical values preceeding the keywords, hour(s) or minute(s), so it is unable to extract the duration when the user tells the system to schedule something for "an hour" rather than "1 hour".

Priority classification also fails when the prompts use negation, as it only evaluates for hardcoded keywords. 

## Reflection
This project taught me that while AI appears to demonstrate incredible capabilities, it often falls short when handling edge cases. Due to being trained on generalized datasets and using a smaller and less advanced model (flan-t5-small), the parser fails to handle nuance as well as I expected.

This led me to a conversation with claude about how I could improve the model, which introduced me to the concept of fine tuning. While I wasn't able to experiment with it in this project due to time constraints and rely on hardcoded mappings to handle tailored inputs for the purposes of this application, I aim to explore fine-tuning given the opportunity.
