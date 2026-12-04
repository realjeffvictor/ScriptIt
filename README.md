# ScriptIt

**From Story Ideas to Production-Ready Screenplays.**

An AI-assisted screenwriting and pre-production platform. Writers can develop stories with AI, have AI generate screenplay drafts for human review and approval, or write independently while AI identifies weaknesses in storyline, dialogue, character development, pacing and consistency. ScriptIt extends AI assistance into script review, character and cast breakdowns, shooting scripts, storyboards and other pre-production workflows.

> Built as a full-stack application: Next.js 14, React, TypeScript, FastAPI, SQLAlchemy, SQLite, Docker Compose, and an AI-assisted creative workflow designed around human review and approval.

**AI suggests. The writer decides.**

---

## Why this project

Writing a screenplay involves much more than generating dialogue. Writers must maintain character consistency, manage story structure, identify plot holes, develop compelling scenes, and eventually translate creative work into practical production documents.

ScriptIt explores how AI can assist across this entire process without removing creative ownership from the writer.

The platform supports two complementary approaches:

| Workflow | Description |
|---|---|
| **AI-assisted creation** | AI develops story concepts, scenes, dialogue or screenplay drafts that the writer reviews, edits and approves. |
| **Human-led writing** | The writer develops the screenplay while AI analyzes weaknesses, inconsistencies, character motivations, dialogue and narrative structure. |
| **Collaborative refinement** | Writer and AI iteratively improve selected story elements while the writer retains creative authority. |

---

## The AI layer

AI is intended to function as a creative collaborator, narrative analyst and production assistant—not simply a text generator.

### 1. AI-assisted screenplay development

- Generate story concepts, premises, outlines, scenes and screenplay drafts.
- Develop dialogue and character interactions.
- Refine selected scenes based on writer instructions.
- Support both AI-first drafting and human-first writing.
- Allow writers to review, edit and approve generated material.

### 2. Intelligent script analysis

AI-assisted analysis is designed to review an entire screenplay and identify:

- Plot holes and storyline inconsistencies.
- Weak character motivations and character arcs.
- Dialogue that feels unnatural, repetitive or inconsistent.
- Continuity problems between scenes.
- Pacing and structural weaknesses.
- Opportunities to strengthen tension and emotional impact.

Rather than automatically rewriting everything, ScriptIt can provide targeted feedback that writers decide whether to apply.

### 3. AI-Powered Pre-Production and Localization

ScriptIt extends AI assistance beyond writing into production preparation and multilingual storytelling.

- **Shooting script generation:** Transform screenplay content into production-oriented scripts.
- **Cast breakdown:** Identify characters, roles, descriptions, and casting information.
- **Script breakdown:** Extract scenes, locations, props, costumes, and production requirements.
- **Storyboard generation:** Translate scenes into visual storyboard concepts and frames.
- **Visual references:** Generate AI storyboard images or upload custom images.
- **AI-powered screenplay translation:** Allow writers to develop their scripts in English and translate them into African languages and local dialects of their choice, helping creators produce stories for audiences in languages they may not personally write fluently.
- **Production preparation:** Generate structured documents and creative materials to support pre-production.

The goal is to make storytelling and production workflows more accessible while preserving the writer's creative intent and enabling stories to reach audiences across linguistic boundaries.

### 4. Human-in-the-loop creative AI

ScriptIt is designed around human oversight.

```text
Writer Input
     │
     ▼
Creative Direction and Context
     │
     ▼
AI Generation / Analysis
     │
     ▼
Review and Suggestions
     │
     ▼
Human Editing and Approval
     │
     ▼
Final Creative Output
```

The writer remains responsible for accepting, rejecting, editing or refining AI-generated content.

---

## AI workflow

```mermaid
flowchart TD
    A[Story Idea or Screenplay] --> B{Writing Approach}

    B --> C[AI Generates Draft]
    B --> D[Writer Creates Script]

    C --> E[Human Review and Editing]
    D --> F[AI Script Analysis]

    F --> G[Weaknesses and Recommendations]
    G --> D

    E --> H[Approved Screenplay]
    H --> I[Whole-Script Review]

    I --> J[Character and Cast Breakdown]
    I --> K[Shooting Script]
    I --> L[Storyboard Generation]
    I --> M[Production Requirements]

    J --> N[Human Review]
    K --> N
    L --> N
    M --> N

    N --> O[Pre-Production Materials]
```

---

## Architecture

```mermaid
flowchart TB
    U[Writer]

    subgraph Frontend
        N[Next.js 14]
        R[React and TypeScript]
        W[Screenwriting Workspace]
        P[Pre-Production Tools]
    end

    subgraph Backend
        F[FastAPI]
        S[Application Services]
        D[SQLAlchemy]
        DB[(SQLite)]
    end

    subgraph AI
        C[Prompt and Context Management]
        L[LLM Integration]
        G[Generation and Analysis]
    end

    O[Screenplays, Feedback and Production Documents]

    U --> N
    N --> R
    R --> W
    R --> P
    W --> F
    P --> F
    F --> S
    S --> D
    D --> DB
    S --> C
    C --> L
    L --> G
    G --> S
    S --> O
    O --> U
```

The architecture separates the frontend, backend application logic, persistence layer and AI-assisted workflows to support maintainability and future expansion.

---

## Features

| Feature | Description | Status |
|---|---|---|
| Screenwriting Workspace | Develop and structure screenplay content | Built |
| AI-Assisted Writing | Generate screenplay material for review and approval | Developing |
| Human-Led Writing | AI feedback on writer-created content | Developing |
| Screenplay Formatting | Structured screenplay writing | Built |
| Script Review | AI-assisted whole-script analysis | Developing |
| Character Development | Character profiles, motivations and arcs | Developing |
| Storyboard Workspace | AI-generated or user-uploaded visual frames | Developing |
| Document Export | PDF, Fountain, FDX and DOCX | Built |
| Shooting Scripts | Production-oriented screenplay generation | Planned |
| Cast Breakdown | Character and casting information extraction | Planned |
| Script Breakdown | Scenes, locations, props and production requirements | Planned |
| African Language Translation | Hausa, Yoruba, Igbo, Twi, Zulu, Swahili and Nigerian Pidgin | Planned |

---

## Technology Stack

| Area | Technologies |
|---|---|
| **Frontend** | Next.js 14, React, TypeScript |
| **Backend** | Python, FastAPI |
| **ORM / Data Access** | SQLAlchemy |
| **Database** | SQLite |
| **AI Engineering** | LLM integration, generative AI, prompt engineering, context-aware generation, AI-assisted analysis, human-in-the-loop workflows |
| **Containerization** | Docker Engine, Docker Compose |
| **Development** | Git, GitHub, Linux, VS Code |
| **Architecture** | Full-stack application, API-driven backend, modular services, database-backed persistence |

---

## AI Engineering Direction

ScriptIt provides a practical environment for exploring AI engineering in a creative domain.

Areas of ongoing development and architectural exploration include:

- LLM integration for writing and analysis.
- Prompt engineering and instruction design.
- Story-aware context management.
- Structured generation for screenplay and production documents.
- Multi-step AI workflow orchestration.
- Human-in-the-loop approval systems.
- Narrative consistency and output quality evaluation.
- Multimodal AI workflows connecting screenplay text and visual storyboards.
- Provider abstraction to support future model integrations.

---

## Getting Started

### Requirements

- Docker Engine
- Docker Compose
- Git

### Run with Docker Compose

```bash
git clone https://github.com/realjeffvictor/ScriptIt.git
cd ScriptIt

sudo docker compose up --build
```

The application services are available at:

| Service | URL |
|---|---|
| Web Application | http://localhost:3000 |
| Backend API | http://localhost:8000 |

The backend reads environment configuration from `backend/.env`, which is mounted into the container.

**Keep secrets in backend environment configuration. Never expose API keys or private credentials through `NEXT_PUBLIC_` variables.** Next.js variables prefixed with `NEXT_PUBLIC_` are exposed to the browser.

To stop the services:

```bash
sudo docker compose down
```

---

## Project Status

**Active Development**

ScriptIt is evolving toward an integrated AI-assisted screenwriting and pre-production environment.

The core application and screenwriting workflows have been built. AI capabilities and advanced production workflows are being expanded iteratively.

Feature status is documented conservatively to distinguish implemented functionality from ongoing development and planned integrations.

---

## Roadmap

- [ ] Expand AI-assisted screenplay generation.
- [ ] Improve context-aware whole-script analysis.
- [ ] Strengthen character and storyline consistency evaluation.
- [ ] Develop automated shooting script generation.
- [ ] Expand AI cast and production breakdown.
- [ ] Improve storyboard generation workflows.
- [ ] Add African language screenplay translation.
- [ ] Expand structured AI output validation.
- [ ] Introduce more advanced AI workflow orchestration and evaluation.

---

## Why ScriptIt?

ScriptIt explores an important AI engineering challenge: building systems that do more than generate text.

A useful creative AI application must preserve context, support iterative refinement, identify inconsistencies, produce structured outputs, and integrate human judgment into the workflow.

The project brings together software engineering, generative AI, creative tooling and human-centered product development.

---

## Author

**Victor Isaac**

- [LinkedIn](https://www.linkedin.com/in/victoronjefuisaac)
- [Email](mailto:jeffvictorit@gmail.com)
- [Portfolio](https://realjeffvictor.github.io)

---

## Disclaimer

ScriptIt is an independently developed project under active development. AI-generated content and recommendations are intended to assist creative professionals and remain subject to human review and approval.
