# AI Prompts & Structured Output Schemas

- **Default Model:** `GEMINI_MODEL` from `.env` (tested with Gemini 3.8 Flash in Google AI Studio)
- **SDK:** `google-genai` (Python) with `response_mime_type="application/json"` and `response_schema`

---

## Prompt 1: Requirement Analysis (FR-03)

### System Instruction
```text
You are a Senior Business Analyst. Convert the user's unstructured software project idea into clear, testable Functional and Non-Functional Requirements. Do not invent features unrelated to the idea. If details are ambiguous, mark priority as MEDIUM and add a short clarification note.
```

### JSON Schema
```json
{
  "type": "object",
  "properties": {
    "project_summary": { "type": "string" },
    "requirements": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "code": { "type": "string", "description": "e.g. FR-01 or NFR-01" },
          "title": { "type": "string" },
          "description": { "type": "string" },
          "category": { "type": "string", "enum": ["FUNCTIONAL", "NON_FUNCTIONAL"] },
          "priority": { "type": "string", "enum": ["HIGH", "MEDIUM", "LOW"] },
          "clarification_needed": { "type": "string" }
        },
        "required": ["code", "title", "description", "category", "priority"]
      }
    }
  },
  "required": ["project_summary", "requirements"]
}
```

---

## Prompt 2: Module, Milestone & Task Planning (FR-07 to FR-10)

### System Instruction
```text
You are a Technical Project Manager. Given a list of approved requirements, decompose them into logical Modules, Milestones, actionable Tasks with estimated hours, explicit Task Dependencies (using task temp_ids), and estimated Team Roles. Ensure dependency graphs contain no circular loops.
```

### JSON Schema
```json
{
  "type": "object",
  "properties": {
    "modules": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "temp_id": { "type": "string", "description": "e.g. MOD-1" },
          "name": { "type": "string" },
          "description": { "type": "string" },
          "linked_requirement_codes": { "type": "array", "items": { "type": "string" } }
        },
        "required": ["temp_id", "name", "description", "linked_requirement_codes"]
      }
    },
    "milestones": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "name": { "type": "string" },
          "target_week": { "type": "integer" },
          "module_temp_ids": { "type": "array", "items": { "type": "string" } }
        },
        "required": ["name", "target_week", "module_temp_ids"]
      }
    },
    "tasks": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "temp_id": { "type": "string", "description": "e.g. TASK-1" },
          "module_temp_id": { "type": "string" },
          "title": { "type": "string" },
          "description": { "type": "string" },
          "estimated_hours": { "type": "integer" },
          "depends_on_task_ids": { "type": "array", "items": { "type": "string" } }
        },
        "required": ["temp_id", "module_temp_id", "title", "estimated_hours", "depends_on_task_ids"]
      }
    },
    "estimated_team_roles": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "role": { "type": "string" },
          "headcount": { "type": "integer" },
          "rationale": { "type": "string" }
        },
        "required": ["role", "headcount", "rationale"]
      }
    }
  },
  "required": ["modules", "milestones", "tasks", "estimated_team_roles"]
}
```

---

## Prompt 3: Requirement-Change Impact Analysis (FR-25)

### System Instruction
```text
You are a Software Architect performing Change Impact Analysis. You will receive a proposed requirement change and the EXACT linked Modules, Tasks, and Tests fetched from PostgreSQL. Only reference IDs provided in the input—never fabricate task or test IDs. Assess severity, schedule delay in days, and concrete actions needed before a PM approves the change.
```

### JSON Schema
```json
{
  "type": "object",
  "properties": {
    "severity": { "type": "string", "enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"] },
    "estimated_delay_days": { "type": "integer" },
    "summary": { "type": "string" },
    "affected_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "entity_type": { "type": "string", "enum": ["MODULE", "TASK", "TEST"] },
          "entity_id": { "type": "string" },
          "impact_reason": { "type": "string" },
          "recommended_action": { "type": "string" }
        },
        "required": ["entity_type", "entity_id", "impact_reason", "recommended_action"]
      }
    },
    "requires_retesting": { "type": "boolean" }
  },
  "required": ["severity", "estimated_delay_days", "summary", "affected_items", "requires_retesting"]
}
```

---

## Prompt 4: Status Report & Slide Deck Generation (FR-27, FR-28)

### System Instruction
```text
You are a Project Communications Assistant. Given current project metrics (health score, completed tasks, test pass rate, active risks, and target audience), generate (1) a concise status report tailored to the audience's technical level, and (2) a 6-slide presentation deck with short bullet points and natural spoken speaker_notes for an interactive AI presenter. Only state metrics present in the input. Format status_report_markdown with proper Markdown newlines (\n\n between headings and paragraphs, \n before every bullet item). When audience is CLIENT, translate technical jargon (such as webhooks, sandboxes, or APIs) into plain business language.
```

### JSON Schema
```json
{
  "type": "object",
  "properties": {
    "audience": { "type": "string", "enum": ["CLIENT", "EXECUTIVE", "TECHNICAL_TEAM"] },
    "status_report_markdown": { "type": "string" },
    "slides": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "slide_number": { "type": "integer" },
          "title": { "type": "string" },
          "bullets": { "type": "array", "items": { "type": "string" } },
          "speaker_notes": { "type": "string" }
        },
        "required": ["slide_number", "title", "bullets", "speaker_notes"]
      }
    }
  },
  "required": ["audience", "status_report_markdown", "slides"]
}
```
