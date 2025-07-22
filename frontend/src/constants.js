import { T } from './translations';

// --- Constants for Paper-Level Analysis ---
export const scoreColors = {
    1: '#6ee7b7', 2: '#a7f3d0', 3: '#fde047', 4: '#fb923c', 5: '#f87171'
};
export const priorityTypes = {
    background: { label: T.backgroundPriority, color: '#3b82f6' },
    method: { label: T.methodPriority, color: '#8b5cf6' },
    result: { label: T.resultComparisonPriority, color: '#14b8a6' },
};

// --- Existing Constants ---
export const colorMap = {
    validity: { 'Fully substantiated': '#22c55e', 'Partially substantiated': '#f59e0b', 'Unsubstantiated': '#ef4444' },
    intent: { 'Background information': '#3b82f6', 'Method': '#8b5cf6', 'Result comparison': '#14b8a6' },
    importance: { '1': '#a7f3d0', '2': '#6ee7b7', '3': '#fde047', '4': '#fb923c', '5': '#f87171' }
};
export const validityMap = { 'Fully substantiated': T.fullySubstantiated, 'Partially substantiated': T.partiallySubstantiated, 'Unsubstantiated': T.unsubstantiated };
export const intentMap = { 'Background information': T.backgroundInfo, 'Method': T.method, 'Result comparison': T.resultComparison };
export const initialSettings = {
    expandAll: false, titleFormat: 'author',
    sections: { intent: true, validity: true, importance: true, summary: true, evidence: true, relevant_quotes_reference: true, }
};
export const initialReferenceSettings = {
    expandAll: false,
    sections: {
        priorityAnalysis: true,
        userGuidance: true,
        keySections: true,
        potentialIssues: true,
    }
};
export const tooltipContent = {
    validity: `Evaluates citation accuracy and fidelity by determining if the source sentence from the reference paper supports the citation sentence.<br><br> - <b>Fully substantiated:</b> The source sentence fully supports the citation sentence.<br> - <b>Partially substantiated:</b> The source sentence supports the citation sentence but with minor discrepancies.<br> - <b>Unsubstantiated:</b> The source sentence does not support the citation sentence.`,
    intent: `Identifies the citation intent - the specific function or purpose that a citation serves within the citing context.<br><br> - <b>Background:</b> Provides context or foundational information.<br> - <b>Method:</b> References methodology, tools, or approaches from the source.<br> - <b>Result:</b> Compares or contrasts findings with the source.`,
    importance: `Assesses the citation's importance for claim-source pair verification on a 1-5 scale.<br><br> - <b>1 (Low):</b> Minor background information.<br> - <b>3 (Medium):</b> Provides moderate support to the citing document.<br> - <b>5 (High):</b> Critical to the work's argument or methodology. Unsubstantiated citations are also rated high (4-5) as they indicate potential verification issues.`
}; 