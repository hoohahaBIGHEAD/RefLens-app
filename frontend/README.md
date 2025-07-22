# My Report App - 인용문 분석 애플리케이션

React와 Vite로 구축된 학술 논문 인용문 분석 도구입니다.

## 🏗️ 아키텍처 개요

### **시스템 구조**
이 프로젝트는 **백엔드 서버가 없는 완전한 프론트엔드 전용 애플리케이션**입니다.

```
┌─────────────────────────────────────┐
│        브라우저 (Client)              │
├─────────────────────────────────────┤
│  React App (my-report-app)          │
│  ├─ UI Components                   │
│  ├─ Chart.js (데이터 시각화)          │
│  ├─ JSON 데이터 로딩                  │
│  └─ 로컬 상태 관리                    │
├─────────────────────────────────────┤
│        정적 JSON 파일들               │
│  ├─ processed_citations_*.json      │
│  └─ reference_analyses_*.json       │
├─────────────────────────────────────┤
│      Firebase Hosting               │
│  (정적 파일 호스팅)                   │
└─────────────────────────────────────┘

❌ 백엔드 서버 없음
❌ 데이터베이스 없음  
❌ API 엔드포인트 없음
```

### **핵심 기술 스택**

| 구분 | 기술 | 버전 | 역할 |
|------|------|------|------|
| **Frontend Framework** | React | 19.1.0 | UI 컴포넌트 |
| **Build Tool** | Vite | 7.0.0 | 개발/빌드 도구 |
| **Chart Library** | Chart.js | 4.5.0 | 데이터 시각화 |
| **Markdown Parser** | marked | 16.0.0 | 텍스트 처리 |
| **Code Quality** | ESLint | 9.29.0 | 코드 검사 |
| **Hosting** | Firebase | - | 정적 호스팅 |
| **Data Source** | JSON Files | - | 로컬 데이터 |

### **데이터 아키텍처**

**데이터 소스:**
- **정적 JSON 파일** - 미리 분석된 인용문 데이터
- **클라이언트 사이드 로딩** - `fetch()` API로 동적 import
- **샘플 데이터 기반** - 실제 PDF 분석 없음

```javascript
// 데이터 로딩 방식
const response = await fetch(dataFile);
const data = await response.json();
```

## 프로젝트 구조

### 🔧 사용자가 직접 편집하는 코드 파일들

```
src/
├── App.jsx                 # 🔥 메인 애플리케이션 컴포넌트 (1400+ 줄)
│                          # - PDF 업로드 UI
│                          # - 사용자 평가 기준 입력
│                          # - 인용문 분석 결과 표시
│                          # - 차트 및 데이터 시각화
├── App.css                # 🎨 애플리케이션 메인 스타일시트
├── index.css              # 🎨 글로벌 CSS 스타일
└── main.jsx               # ⚡ React 애플리케이션 진입점
```

**주요 편집 포인트:**
- `src/App.jsx`: 모든 UI 컴포넌트와 비즈니스 로직이 포함된 핵심 파일
- `src/App.css`: 커스텀 스타일링 및 반응형 디자인
- `src/index.css`: 전역 스타일 및 CSS 변수 설정

### 📊 데이터 파일들 (필요시 편집 가능)

```
src/assets/
└── processed_citations_*.json    # 처리된 인용문 분석 데이터

reference_analyses_*.json         # 참조 분석 데이터 (루트 디렉토리)
```

### ⚙️ 설정 파일들 (필요시 편집)

```
├── vite.config.js          # Vite 빌드 도구 설정
├── eslint.config.js        # ESLint 코드 품질 규칙
├── firebase.json           # Firebase 배포 설정
├── package.json            # 프로젝트 의존성 및 스크립트
└── index.html              # HTML 템플릿 (타이틀, 메타 태그 등)
```

### 🚫 자동 생성/관리되는 파일들 (편집 금지)

```
├── package-lock.json       # npm 의존성 잠금 파일
├── node_modules/           # (보이지 않음) npm 패키지들
└── dist/                   # (빌드시 생성) 배포용 파일들
```

### 📁 정적 자원들

```
public/
└── vite.svg               # Vite 로고 파일
src/assets/
└── react.svg              # React 로고 파일
```

## 개발 가이드

### 주요 편집 대상 파일

1. **`src/App.jsx`** - 가장 중요한 파일
   - 컴포넌트 구조 수정
   - 새로운 기능 추가
   - UI 레이아웃 변경
   - 데이터 처리 로직 수정

2. **`src/App.css`** - 스타일링
   - 색상 테마 변경
   - 레이아웃 조정
   - 반응형 디자인 수정

3. **`src/index.css`** - 전역 설정
   - CSS 변수 수정
   - 폰트 설정
   - 기본 스타일

### 개발 명령어

```bash
# 개발 서버 실행
npm run dev

# 프로덕션 빌드
npm run build

# 빌드 결과 미리보기
npm run preview

# 코드 품질 검사
npm run lint
```

### 파일 구조 특징

- **단일 컴포넌트 구조**: 모든 UI 로직이 `App.jsx`에 집중되어 있음
- **CSS-in-JS + 외부 CSS**: 인라인 스타일과 CSS 파일을 병행 사용
- **동적 데이터 로딩**: JSON 파일을 `fetch()`로 동적 로드
- **반응형 디자인**: 모바일/데스크톱 대응

### 주요 기능별 코드 위치

| 기능 | 파일 위치 | 설명 |
|------|-----------|------|
| PDF 업로드 | `App.jsx` 줄 400-500 | 파일 선택 및 업로드 UI |
| 사용자 평가 입력 | `App.jsx` 줄 500-600 | 평가 기준 텍스트 입력 |
| 차트 표시 | `App.jsx` 줄 800-1000 | Chart.js 기반 차트 컴포넌트 |
| 분석 결과 표시 | `App.jsx` 줄 1000-1400 | 데이터 테이블 및 상세 정보 |
| 스타일링 | `App.css` | 모든 커스텀 스타일 |

### 개발 시 주의사항

1. `App.jsx`는 1400줄이 넘는 대용량 파일이므로 섹션별로 나누어 편집
2. JSON 파일명에 특수문자가 있어 동적 import 사용 (`fetch()`)
3. 차트 라이브러리는 Chart.js 4.5.0 버전 사용
4. 반응형 디자인을 위해 CSS Grid와 Flexbox 혼용

## 🌐 배포 및 호스팅

### **배포 플랫폼**
- **Firebase Hosting** - Google의 정적 사이트 호스팅 서비스
- **SPA (Single Page Application)** 구조
- **CDN을 통한 전 세계 배포** - 빠른 로딩 속도

### **배포 설정**
```json
// firebase.json
{
  "hosting": {
    "public": "dist",           // 빌드 결과물 폴더
    "rewrites": [{              // SPA 라우팅 지원
      "source": "**",
      "destination": "/index.html"
    }]
  }
}
```

### **배포 명령어**
```bash
# 프로덕션 빌드
npm run build

# Firebase 배포 (firebase-tools 필요)
firebase deploy
```

## 📊 데이터 구조 상세

### **JSON 데이터 파일 구조**

**1. 문장 단위 분석 데이터** (`processed_citations_*.json`)
```json
{
  "metadata": {
    "total_citations": 100,
    "analysis_date": "2024-01-01",
    "user_evaluation_criteria": "..."
  },
  "results": [
    {
      "citation": "인용문 텍스트",
      "validity_assessment": "Fully substantiated",
      "intent_category": "Background information", 
      "importance_assessment": 3,
      "ref_title": "참조 논문 제목"
    }
  ]
}
```

**2. 논문 단위 분석 데이터** (`reference_analyses_*.json`)
```json
{
  "metadata": {
    "total_references": 50,
    "analysis_scope": "논문별 우선순위 분석"
  },
  "reference_analyses": {
    "논문제목": {
      "background_priority_score": 3,
      "method_priority_score": 2,
      "result_comparison_priority_score": 1,
      "background_priority_reasoning": "배경 설명...",
      "method_priority_reasoning": "방법론 설명...",
      "result_comparison_priority_reasoning": "결과 비교 설명..."
    }
  }
}
```

## ⚠️ 현재 제약사항 및 특징

### **✅ 현재 지원 기능**
- **정적 데이터 시각화** - 미리 분석된 인용문 데이터 표시
- **인터랙티브 차트** - 클릭 가능한 파이 차트
- **필터링 및 정렬** - 다양한 조건으로 데이터 필터링
- **반응형 UI** - 모바일/데스크톱 대응
- **다크/라이트 테마** - 사용자 선호도 지원
- **폰트 크기 조절** - 접근성 향상

### **❌ 현재 미지원 기능**
- **실제 PDF 분석** - 파일 업로드는 UI만 존재
- **실시간 데이터 처리** - 정적 JSON 파일만 지원
- **사용자 데이터 저장** - 로컬 스토리지만 활용
- **백엔드 API 연동** - 서버 사이드 처리 없음
- **데이터베이스 연결** - 파일 기반 데이터만

### **🔮 확장 가능성**
이 프로젝트를 실제 서비스로 확장하려면:

1. **백엔드 추가** - FastAPI, Django, Express 등
2. **PDF 분석 엔진** - Python 기반 NLP 파이프라인
3. **데이터베이스** - PostgreSQL, MongoDB 등
4. **AI/ML 모델** - 인용문 분석을 위한 머신러닝 모델
5. **사용자 인증** - 회원가입/로그인 시스템

### **🎯 프로젝트 목적**
- **학술 연구 도구 프로토타입** - 인용문 분석 시각화
- **UI/UX 데모** - 데이터 시각화 인터페이스 검증
- **기술 스택 검증** - React + Chart.js 조합 테스트

이 README를 참고하여 필요한 파일만 편집하시기 바랍니다!
