# RefLens - Citation Analysis Application

A scholarly paper citation analysis tool built with React and Vite.

## 🏗️ Architecture Overview

### **System Structure**
This project is a **backend-less, fully frontend-only application** (in this specific conceptual view, although connected to backend API in the broader RefLens system).

```
┌─────────────────────────────────────┐
│        Browser (Client)             │
├─────────────────────────────────────┤
│  React App (my-report-app)          │
│  ├─ UI Components                   │
│  ├─ Chart.js (Data Visualization)   │
│  ├─ JSON Data Loading               │
│  └─ Local State Management          │
├─────────────────────────────────────┤
│        Static JSON Files            │
│  ├─ processed_citations_*.json      │
│  └─ reference_analyses_*.json       │
├─────────────────────────────────────┤
│      Firebase Hosting               │
│  (Static File Hosting)              │
└─────────────────────────────────────┘

❌ No Backend Server (in standalone mode)
❌ No Database
❌ No API Endpoints (in standalone mode)
```

### **Core Tech Stack**

| Category | Technology | Version | Role |
|----------|------------|---------|------|
| **Frontend Framework** | React | 19.1.0 | UI Components |
| **Build Tool** | Vite | 7.0.0 | Development/Build Tool |
| **Chart Library** | Chart.js | 4.5.0 | Data Visualization |
| **Markdown Parser** | marked | 16.0.0 | Text Processing |
| **Code Quality** | ESLint | 9.29.0 | Code Inspection |
| **Hosting** | Firebase | - | Static Hosting |
| **Data Source** | JSON Files | - | Local Data |

### **Data Architecture**

**Data Source:**
- **Static JSON Files** - Pre-analyzed citation data
- **Client-side Loading** - Dynamic import via `fetch()` API
- **Sample Data Based** - No actual PDF analysis on client-side

```javascript
// Data Loading Method
const response = await fetch(dataFile);
const data = await response.json();
```

## Project Structure

### 🔧 Key Editable Files

```
src/
├── App.jsx                 # 🔥 Main Application Component (1400+ lines)
│                          # - PDF Upload UI
│                          # - User Evaluation Criteria Input
│                          # - Citation Analysis Results Display
│                          # - Charts and Data Visualization
├── App.css                # 🎨 Application Main Stylesheet
├── index.css              # 🎨 Global CSS Styles
└── main.jsx               # ⚡ React Application Entry Point
```

**Key Editing Points:**
- `src/App.jsx`: Core file containing all UI components and business logic
- `src/App.css`: Custom styling and responsive design
- `src/index.css`: Global styles and CSS variable settings

### 📊 Data Files (Editable if needed)

```
src/assets/
└── processed_citations_*.json    # Processed citation analysis data

reference_analyses_*.json         # Reference analysis data (root directory)
```

### ⚙️ Configuration Files (Edit if needed)

```
├── vite.config.js          # Vite build configuration
├── eslint.config.js        # ESLint code quality rules
├── firebase.json           # Firebase deployment configuration
├── package.json            # Project dependencies and scripts
└── index.html              # HTML template (Title, Meta tags, etc.)
```

### 🚫 Automatically Generated/Managed Files (Do Not Edit)

```
├── package-lock.json       # npm dependency lock file
├── node_modules/           # (Hidden) npm packages
└── dist/                   # (Created on build) Deployment files
```

### 📁 Static Resources

```
public/
└── vite.svg               # Vite logo file
src/assets/
└── react.svg              # React logo file
```

## Development Guide

### Main Files to Edit

1. **`src/App.jsx`** - The most important file
   - Component structure modification
   - Adding new features
   - UI layout changes
   - Data processing logic modification

2. **`src/App.css`** - Styling
   - Color theme changes
   - Layout adjustments
   - Responsive design modifications

3. **`src/index.css`** - Global Settings
   - CSS variable modifications
   - Font settings
   - Basic styles

### Development Commands

```bash
# Run Development Server
npm run dev

# Production Build
npm run build

# Preview Build Result
npm run preview

# Code Quality Check
npm run lint
```

### File Structure Features

- **Single Component Structure**: All UI logic is concentrated in `App.jsx`
- **CSS-in-JS + External CSS**: Parallel use of inline styles and CSS files
- **Dynamic Data Loading**: Dynamic loading of JSON files via `fetch()`
- **Responsive Design**: Mobile/Desktop support

### Code Location by Feature

| Feature | File Location | Description |
|---------|---------------|-------------|
| PDF Upload | `App.jsx` lines 400-500 | File selection and upload UI |
| User Evaluation Input | `App.jsx` lines 500-600 | Evaluation criteria text input |
| Chart Display | `App.jsx` lines 800-1000 | Chart.js based chart component |
| Analysis Result Display | `App.jsx` lines 1000-1400 | Data table and detailed information |
| Styling | `App.css` | All custom styles |

### Development Precautions

1. `App.jsx` is a large file over 1400 lines, so edit by section.
2. JSON filenames contain special characters, so use dynamic import (`fetch()`).
3. Chart library uses Chart.js version 4.5.0.
4. Use a mix of CSS Grid and Flexbox for responsive design.

## 🌐 Deployment and Hosting

### **Deployment Platform**
- **Firebase Hosting** - Google's static site hosting service
- **SPA (Single Page Application)** structure
- **Global Deployment via CDN** - Fast loading speeds

### **Deployment Configuration**
```json
// firebase.json
{
  "hosting": {
    "public": "dist",           // Build output folder
    "rewrites": [{              // SPA routing support
      "source": "**",
      "destination": "/index.html"
    }]
  }
}
```

### **Deployment Commands**
```bash
# Production Build
npm run build

# Firebase Deploy (requires firebase-tools)
firebase deploy
```

## 📊 Detailed Data Structure

### **JSON Data File Structure**

**1. Sentence-level Analysis Data** (`processed_citations_*.json`)
```json
{
  "metadata": {
    "total_citations": 100,
    "analysis_date": "2024-01-01",
    "user_evaluation_criteria": "..."
  },
  "results": [
    {
      "citation": "Citation text",
      "validity_assessment": "Fully substantiated",
      "intent_category": "Background information", 
      "importance_assessment": 3,
      "ref_title": "Reference Paper Title"
    }
  ]
}
```

**2. Paper-level Analysis Data** (`reference_analyses_*.json`)
```json
{
  "metadata": {
    "total_references": 50,
    "analysis_scope": "Priority analysis by paper"
  },
  "reference_analyses": {
    "Paper Title": {
      "background_priority_score": 3,
      "method_priority_score": 2,
      "result_comparison_priority_score": 1,
      "background_priority_reasoning": "Background explanation...",
      "method_priority_reasoning": "Methodology explanation...",
      "result_comparison_priority_reasoning": "Result comparison explanation..."
    }
  }
}
```

## ⚠️ Current Limitations and Features

### **✅ Currently Supported Features**
- **Static Data Visualization** - Display pre-analyzed citation data
- **Interactive Charts** - Clickable pie charts
- **Filtering and Sorting** - Data filtering by various conditions
- **Responsive UI** - Mobile/Desktop support
- **Dark/Light Theme** - User preference support
- **Font Size Adjustment** - Improved accessibility

### **❌ Currently Unsupported Features**
- **Actual PDF Analysis** - File upload is UI only
- **Real-time Data Processing** - Supports static JSON files only
- **User Data Storage** - Uses local storage only
- **Backend API Integration** - No server-side processing
- **Database Connection** - File-based data only

### **🔮 Future Scalability**
To expand this project into a real service:

1. **Add Backend** - FastAPI, Django, Express, etc.
2. **PDF Analysis Engine** - Python-based NLP pipeline
3. **Database** - PostgreSQL, MongoDB, etc.
4. **AI/ML Models** - Machine learning models for citation analysis
5. **User Authentication** - Sign-up/Login system

### **🎯 Project Purpose**
- **Scholarly Research Tool Prototype** - Citation analysis visualization
- **UI/UX Demo** - Data visualization interface verification
- **Tech Stack Verification** - React + Chart.js combination test

Please refer to this README and edit only necessary files!
