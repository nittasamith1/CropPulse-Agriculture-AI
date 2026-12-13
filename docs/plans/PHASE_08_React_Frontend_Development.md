# Phase 8 — Frontend Development (React, TypeScript & Tailwind CSS)

**Goal:** Build a clean, accessible, farmer-friendly web application using **React + TypeScript + Tailwind CSS** covering all user journeys without out-of-scope clutter.

---

## 1. Objectives
1. Scaffold a modern Vite + React + TypeScript + Tailwind CSS application in `frontend/`.
2. Design a high-clarity, mobile-responsive interface using plain, understandable agricultural language.
3. Implement all required farmer views: Authentication, Disease Detection + Grad-CAM, Environmental Risk Assessment, AI Farmer Assistant, Diagnosis History, and Simple Diagnosis Report.
4. Handle loading states, `UNCERTAIN` / blurry-image warnings, and API errors gracefully.

---

## 2. Application Pages & Components

| Route / View | Key Functionality |
| :--- | :--- |
| `/login`, `/register` | User registration & JWT sign-in with form validation |
| `/` (Dashboard) | Quick navigation cards: Leaf Scan, Disease Risk Check, Ask AI Assistant, Recent Diagnoses |
| `/detect` (Disease Detection) | Crop selector, drag-and-drop/camera leaf upload, image preview, confidence bar, status badge (`Confirmed` vs. `Uncertain`), **Grad-CAM visual explanation**, *"Explain this result in AI Assistant"* button |
| `/risk` (Disease Risk) | Structured input form (`crop_type`, `temperature`, `humidity`, `rainfall`, `soil_ph`, `crop_growth_stage`) displaying `Low` / `Medium` / `High` risk badge, probability breakdown, and key risk factors |
| `/assistant` (AI Farmer Assistant) | Conversational chat UI with suggested farmer questions, detected intent chip, simple-language answers, collapsible **Retrieved Sources / References** panel, and context-aware follow-up support |
| `/history` (Diagnosis History) | Filterable list of past disease scans and risk assessments |
| `/report/:id` (Simple Diagnosis Report) | Clean, farmer-readable & printable/downloadable summary showing leaf image, Grad-CAM heatmap, prediction, confidence status, and safe precautions |

---

## 3. Detailed Tasks
1. **Project Setup (`frontend/`):**
   - Initialize Vite React + TypeScript + Tailwind CSS (`package.json`, `tsconfig.json`, `tailwind.config.js`).
   - Configure centralized typed API client (`src/api/client.ts`) with JWT token attachment and 401 handling.
2. **Core UI & Reliability UX:**
   - Render clear warning banners when the backend returns `UNCERTAIN`, `QUALITY_WARNING` (blurry image), or crop mismatch — never disguising uncertain outputs as confirmed diagnoses.
   - Visually separate **Evidence from Agricultural Documents** (with source title/institution) from **General Precautions** inside the AI Assistant chat bubble.
3. **End-to-End Integration with FastAPI:**
   - Verify CORS, multipart file upload for `/api/disease/predict`, JSON requests for `/api/risk/predict` and `/api/assistant/chat`, and static/API image rendering for Grad-CAM overlays.

---

## 4. Deliverable & Exit Criteria
- Production-built React + TypeScript + Tailwind CSS frontend (`npm run build` succeeds with zero TypeScript errors).
- Responsive layout verified on desktop and mobile viewports.
- Full UI walkthrough verified against live FastAPI backend.
