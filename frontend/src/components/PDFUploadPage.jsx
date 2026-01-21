import React, { useState, useMemo, useRef } from 'react';
import { T } from '../translations';
import StickyControls from './StickyControls';
import PDFUploadComponent from './PDFUploadComponent';
import ServiceIntro from './ServiceIntro';
import Header from './Header';
import { useStatusSocket } from '../hooks/useStatusSocket';
import StatusDisplay from './StatusDisplay';
import { marked } from 'marked';

// Markdown Viewer Component
const MarkdownViewer = ({ content }) => {
    const htmlContent = marked(content);
    return (
        <div
            style={{
                width: '100%',
                maxHeight: '200px', // Increased height
                overflowY: 'auto', // Added scroll
                backgroundColor: 'var(--subtle-bg)',
                border: '1px solid var(--border-color)',
                borderRadius: '0.5rem',
                padding: '1rem', // Added padding
                lineHeight: '1.6' // Added line spacing
            }}
            dangerouslySetInnerHTML={{ __html: htmlContent }}
        />
    );
};

const PDFUploadPage = ({ onAnalysisComplete, onFileChange, theme, onThemeToggle, onFontSizeIncrease, onFontSizeDecrease, onFontSizeReset, fontSize }) => {

    const [selectedFile, setSelectedFile] = useState(null);
    const [citationPrompt, setCitationPrompt] = useState(T.defaultCitationPrompt); // Citation prompt

    // Custom success state management
    const [isSubmitting, setIsSubmitting] = useState(false);

    // Stage 1 analysis result storage
    const [firstStageResult, setFirstStageResult] = useState(null);

    // WebSocket and state management
    const [clientId, setClientId] = useState(null);
    const { statusHistory, isConnected } = useStatusSocket(clientId);

    // Reference prompt configuration
    const [userLevel, setUserLevel] = useState('expert');
    const [analysisFocus, setAnalysisFocus] = useState('comprehensive');
    const [targetAudience, setTargetAudience] = useState('reviewer');
    const [referencePrompt, setReferencePrompt] = useState(T.defaultReferencePrompt);
    const [useFastMode, setUseFastMode] = useState(true); // Default to Fast Mode

    // Model Selection State
    const [modelSelectionMode, setModelSelectionMode] = useState('basic'); // 'basic' | 'advanced'
    const [reasoningModel, setReasoningModel] = useState('gemini-2.5-flash');
    const [extractionModel, setExtractionModel] = useState('gemini-2.5-flash');

    // Collapsible sections
    const [citationPromptExpanded, setCitationPromptExpanded] = useState(false);
    const [referencePromptExpanded, setReferencePromptExpanded] = useState(false);

    const fileInputRef = useRef(null);

    const handleFileSelect = (file) => {
        setSelectedFile(file);
        // Start WebSocket connection upon file selection
        if (!clientId) {
            setClientId(Date.now().toString());
        }
    };

    const handleViewSample = async () => {
        setIsSubmitting(true);
        try {
            const citationFile = "/assets/Bert Pre-training of deep bidirectional transformers for language understanding (2018 Jacob Devlin)_processed_citations.json";
            const referenceFile = "/assets/Bert Pre-training of deep bidirectional transformers for language understanding (2018 Jacob Devlin)_reference_analyses.json";

            const [citationRes, referenceRes] = await Promise.all([
                fetch(citationFile),
                fetch(referenceFile)
            ]);

            if (!citationRes.ok || !referenceRes.ok) {
                throw new Error(`Failed to load sample files. Citation: ${citationRes.status}, Reference: ${referenceRes.status}`);
            }

            const [citationData, referenceData] = await Promise.all([
                citationRes.json(),
                referenceRes.json()
            ]);

            // Combine both data and pass to onAnalysisComplete
            onAnalysisComplete({
                sentence_verification_analysis: citationData,
                reference_verification_analysis: referenceData,
            });

        } catch (error) {
            console.error("Error loading sample data:", error);
            alert(`Failed to load sample analysis files. Please check the console for details.`);
        } finally {
            setIsSubmitting(false);
        }
    };

    const handlePreviousAnalysisClick = () => {
        fileInputRef.current.click();
    };

    const handleLocalFileChange = (event) => {
        onFileChange(event, false); // isAdditional = false
    };

    // --- Custom form submission handler ---
    const handleFormSubmit = async () => {
        // **1. Check if a PDF file is selected.**
        if (!selectedFile) {
            alert("Please select a PDF file to analyze.");
            return;
        }
        if (!isConnected) {
            alert("Not connected to the server. Please try again in a moment.");
            // Connection retry logic can be added
            if (!clientId) setClientId(Date.now().toString());
            return;
        }

        // **2. Change button state to 'submitting'.**
        setIsSubmitting(true);

        // **3. Create FormData object to send to the backend.**
        const formData = new FormData();
        // The key 'file' must match the 'file' in `upload_pdf(file: ...)` in backend's main.py.
        formData.append('file', selectedFile);

        // **4. Call the backend API.**
        try {
            console.log(`Sending PDF file to backend (/api/upload?client_id=${clientId})...`);

            const response = await fetch(`http://localhost:8000/api/upload?client_id=${clientId}`, {
                method: 'POST',
                body: formData, // Send the FormData with the file in the body.
            });

            if (response.ok) {
                const result = await response.json();
                console.log("Received stage 1 processing results from backend:", result);
                setFirstStageResult(result); // Save stage 1 results
                alert(`Analysis Stage 1 Complete: ${result.message}`);
            }
            else {
                const errorData = await response.json();
                alert(`Upload failed: ${errorData.detail || 'An error occurred on the server.'}`);
                console.error("Server response error:", errorData);
            }

        } catch (error) {
            alert("A network error occurred during upload. Please check the backend server status.");
            console.error('Fetch API error:', error);
        } finally {
            // **5. Revert button state.**
            setIsSubmitting(false);
        }
    };

    const startFinalAnalysis = async () => {
        if (!firstStageResult || !firstStageResult.paper_name_stem) return;

        setIsSubmitting(true);
        try {
            const response = await fetch('http://localhost:8000/api/finalize_analysis', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    paper_name_stem: firstStageResult.paper_name_stem,
                    client_id: clientId,
                    force_reprocess_md: false, // This value can be controlled from the UI if needed.
                    // --- Add new settings ---
                    citation_prompt: citationPrompt,
                    user_level: userLevel,
                    analysis_focus: analysisFocus,
                    target_audience: targetAudience,
                    reference_prompt: referencePrompt,
                    use_fast_reference_parsing: useFastMode,
                    ai_model_config: modelSelectionMode === 'advanced' ? {
                        reasoning_model: reasoningModel,
                        extraction_model: extractionModel
                    } : null
                }),
            });

            if (response.ok) {
                const finalData = await response.json();
                console.log("Received final analysis data:", finalData);
                // Call the callback function from App.jsx
                onAnalysisComplete(finalData);
            } else {
                const errorData = await response.json();
                alert(`Final analysis failed: ${errorData.detail || 'Server error'}`);
                console.error("Final analysis API error:", errorData);
            }
        } catch (error) {
            alert("A network error occurred during final analysis.");
            console.error('Finalize analysis error:', error);
        } finally {
            setIsSubmitting(false);
        }
    };

    const handlePreAnalysisCheck = async () => {
        if (!firstStageResult || !firstStageResult.paper_name_stem) {
            alert("You must first upload a PDF and complete the initial analysis.");
            return;
        }

        try {
            const response = await fetch('http://localhost:8000/api/check_references', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ paper_name_stem: firstStageResult.paper_name_stem }),
            });

            if (response.ok) {
                const checkData = await response.json();
                const { total_references, available_references_count, missing_references } = checkData;

                let confirmationMessage = `${available_references_count} out of ${total_references} reference files are ready.\n\n`;
                if (missing_references.length > 0) {
                    confirmationMessage += `The following ${missing_references.length} papers are missing:\n- ${missing_references.join('\n- ')}\n\n`;
                }
                confirmationMessage += "Do you want to proceed with the analysis?";

                if (window.confirm(confirmationMessage)) {
                    startFinalAnalysis();
                }
            } else {
                const errorData = await response.json();
                alert(`Failed to check references: ${errorData.detail || 'Server error'}`);
            }
        } catch (error) {
            alert("A network error occurred while checking references.");
            console.error('Check references error:', error);
        }
    };


    const loadAnalysisFromFiles = (citationData, referenceData) => {
        // Store both analysis files data and show results
        if (citationData && citationData.metadata && citationData.results) {
            // Update citation data metadata with current prompts
            const updatedCitationMetadata = {
                ...citationData.metadata,
                user_evaluation_criteria: citationPrompt
            };
            // setMetadata(updatedCitationMetadata); // Removed as per new_code
            // setFullData(citationData.results); // Removed as per new_code
            // setActiveFilters({}); // Removed as per new_code
        }

        if (referenceData && referenceData.metadata && referenceData.reference_analyses) {
            // Update reference data metadata with current configuration
            const updatedReferenceMetadata = {
                ...referenceData.metadata,
                user_level: userLevel,
                analysis_focus: analysisFocus,
                target_audience: targetAudience,
                user_evaluation_criteria: referencePrompt
            };
            // setReferenceMetadata(updatedReferenceMetadata); // Removed as per new_code
            const transformedData = Object.entries(referenceData.reference_analyses).map(([paperTitle, analysis]) => ({
                paperTitle,
                ...analysis,
                totalScore: (analysis.background_priority_score || 0) +
                    (analysis.method_priority_score || 0) +
                    (analysis.result_comparison_priority_score || 0)
            }));
            // setReportData(transformedData); // Removed as per new_code
            // setReferenceActiveFilters({}); // Removed as per new_code
        }

        // Hide upload page and show results
        // setShowUploadPage(false); // Removed as per new_code
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', width: '100%', minHeight: '100vh', padding: '1rem' }}>
            <StickyControls
                onThemeToggle={onThemeToggle}
                theme={theme}
                isReportLoaded={false}
                onFontSizeIncrease={onFontSizeIncrease}
                onFontSizeDecrease={onFontSizeDecrease}
                onFontSizeReset={onFontSizeReset}
                fontSize={fontSize}
            />
            {/* --- Use custom form submission handler --- */}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', width: '100%', maxWidth: '1280px', padding: '0 1rem' }}>
                <Header
                    title={T.pdfUploadTitle}
                    subtitle={T.pdfUploadSubtitle}
                    fontSize={fontSize}
                />

                {/* Service Description */}
                <div className="card" style={{ width: '100%', marginBottom: '1.5rem', textAlign: 'center' }}>
                    <h2 style={{ fontSize: `${1.375 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem', color: 'var(--accent-color)' }}>
                        {T.serviceDescription}
                    </h2>
                    <p style={{ color: 'var(--text-color-light)', marginBottom: '1.5rem', fontSize: `${1 * fontSize}rem`, lineHeight: '1.6' }}>
                        {T.serviceExplanation}
                    </p>

                    {/* Usage Instructions */}
                    <div style={{ textAlign: 'left', backgroundColor: 'var(--subtle-bg)', padding: '1.5rem', borderRadius: '0.5rem', border: '1px solid var(--border-color)' }}>
                        <h3 style={{ fontSize: `${1.125 * fontSize}rem`, fontWeight: '600', marginBottom: '1rem', color: 'var(--text-color)' }}>
                            {T.usageTitle}
                        </h3>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)' }}>
                            <p>{T.usageStep1}</p>
                            <p>{T.usageStep2}</p>
                            <p>{T.usageStep3}</p>
                            <p>{T.usageStep4}</p>
                        </div>
                    </div>
                </div>

                {/* View Sample Analysis Button */}
                <div className="card" style={{ width: '100%', marginBottom: '1.5rem', textAlign: 'center' }}>
                    <div style={{ display: 'flex', gap: '1rem' }}>
                        <button
                            type="button"
                            onClick={handleViewSample}
                            style={{
                                flex: 1,
                                fontSize: `${1.125 * fontSize}rem`,
                                padding: '1rem',
                                cursor: 'pointer',
                                backgroundColor: 'var(--subtle-bg)',
                                color: 'var(--text-color)',
                                fontWeight: '600',
                                borderRadius: '0.5rem',
                                border: '2px solid var(--accent-color)',
                            }}
                        >
                            {T.viewSampleBtn}
                        </button>
                        <button
                            type="button"
                            onClick={handlePreviousAnalysisClick}
                            style={{
                                flex: 1,
                                fontSize: `${1.125 * fontSize}rem`,
                                padding: '1rem',
                                cursor: 'pointer',
                                backgroundColor: 'var(--subtle-bg)',
                                color: 'var(--text-color)',
                                fontWeight: '600',
                                borderRadius: '0.5rem',
                                border: '2px solid var(--accent-color)',
                            }}
                        >
                            View Previous Analysis
                        </button>
                    </div>
                </div>

                {/* Hidden file input */}
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleLocalFileChange}
                    style={{ display: 'none' }}
                    accept=".json"
                />

                {/* PDF Upload Section */}
                <PDFUploadComponent
                    onFileSelect={handleFileSelect}
                    selectedFile={selectedFile}
                    isAnalyzing={isSubmitting}
                    fontSize={fontSize}
                />

                {/* Citation Prompt Section - Collapsible */}
                <div className="card" style={{ width: '100%', marginBottom: '1.5rem' }}>
                    <button
                        type="button"
                        onClick={() => setCitationPromptExpanded(!citationPromptExpanded)}
                        style={{
                            width: '100%',
                            textAlign: 'left',
                            background: 'none',
                            border: 'none',
                            cursor: 'pointer',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            padding: 0,
                            marginBottom: citationPromptExpanded ? '1rem' : 0
                        }}
                    >
                        <h2 style={{ fontSize: `1.25rem`, fontWeight: 'bold', margin: 0 }}>
                            {T.citationPromptTitle}
                        </h2>
                        <span style={{ fontSize: '1.2rem', color: 'var(--text-color-light)' }}>
                            {citationPromptExpanded ? '▼' : '▶'}
                        </span>
                    </button>
                    {citationPromptExpanded && (
                        <textarea
                            value={citationPrompt}
                            onChange={(e) => setCitationPrompt(e.target.value)}
                            placeholder={T.defaultCitationPrompt}
                            style={{
                                width: '90%',
                                height: '150px',
                                padding: '1rem',
                                fontSize: `1rem`,
                                border: '1px solid var(--border-color)',
                                borderRadius: '0.5rem',
                                backgroundColor: 'var(--card-bg-color)',
                                color: 'var(--text-color)',
                                resize: 'vertical',
                                fontFamily: 'inherit',
                                lineHeight: '1.5'
                            }}
                        />
                    )}
                </div>

                {/* Reference Prompt Configuration Section - Collapsible */}
                <div className="card" style={{ width: '100%', marginBottom: '1.5rem' }}>
                    <button
                        type="button"
                        onClick={() => setReferencePromptExpanded(!referencePromptExpanded)}
                        style={{
                            width: '100%',
                            textAlign: 'left',
                            background: 'none',
                            border: 'none',
                            cursor: 'pointer',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            padding: 0,
                            marginBottom: referencePromptExpanded ? '1rem' : 0
                        }}
                    >
                        <h2 style={{ fontSize: `1.25rem`, fontWeight: 'bold', margin: 0 }}>
                            {T.referencePromptTitle}
                        </h2>
                        <span style={{ fontSize: '1.2rem', color: 'var(--text-color-light)' }}>
                            {referencePromptExpanded ? '▼' : '▶'}
                        </span>
                    </button>

                    {referencePromptExpanded && (
                        <>
                            {/* Configuration dropdowns */}
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem', marginBottom: '1rem' }}>
                                <div>
                                    <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                        {T.userLevelLabel}
                                    </label>
                                    <select
                                        value={userLevel}
                                        onChange={(e) => setUserLevel(e.target.value)}
                                        style={{
                                            width: '100%',
                                            padding: '0.5rem',
                                            fontSize: `${0.875 * fontSize}rem`,
                                            border: '1px solid var(--border-color)',
                                            borderRadius: '0.375rem',
                                            backgroundColor: 'var(--card-bg-color)',
                                            color: 'var(--text-color)',
                                        }}
                                    >
                                        <option value="beginner">{T.userLevels.beginner}</option>
                                        <option value="intermediate">{T.userLevels.intermediate}</option>
                                        <option value="expert">{T.userLevels.expert}</option>
                                    </select>
                                </div>

                                <div>
                                    <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                        {T.analysisFocusLabel}
                                    </label>
                                    <select
                                        value={analysisFocus}
                                        onChange={(e) => setAnalysisFocus(e.target.value)}
                                        style={{
                                            width: '100%',
                                            padding: '0.5rem',
                                            fontSize: `${0.875 * fontSize}rem`,
                                            border: '1px solid var(--border-color)',
                                            borderRadius: '0.375rem',
                                            backgroundColor: 'var(--card-bg-color)',
                                            color: 'var(--text-color)',
                                        }}
                                    >
                                        <option value="comprehensive">{T.analysisFocus.comprehensive}</option>
                                        <option value="methodology">{T.analysisFocus.methodology}</option>
                                        <option value="background">{T.analysisFocus.background}</option>
                                        <option value="validation">{T.analysisFocus.validation}</option>
                                    </select>
                                </div>

                                <div>
                                    <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                        {T.targetAudienceLabel}
                                    </label>
                                    <select
                                        value={targetAudience}
                                        onChange={(e) => setTargetAudience(e.target.value)}
                                        style={{
                                            width: '100%',
                                            padding: '0.5rem',
                                            fontSize: `${0.875 * fontSize}rem`,
                                            border: '1px solid var(--border-color)',
                                            borderRadius: '0.375rem',
                                            backgroundColor: 'var(--card-bg-color)',
                                            color: 'var(--text-color)',
                                        }}
                                    >
                                        <option value="reviewer">{T.targetAudience.reviewer}</option>
                                        <option value="author">{T.targetAudience.author}</option>
                                        <option value="student">{T.targetAudience.student}</option>
                                        <option value="researcher">{T.targetAudience.researcher}</option>
                                    </select>
                                </div>
                            </div>

                            {/* Reference prompt textarea */}
                            <div>
                                <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                    {T.referencePromptLabel}
                                </label>
                                <textarea
                                    value={referencePrompt}
                                    onChange={(e) => setReferencePrompt(e.target.value)}
                                    placeholder={T.defaultReferencePrompt}
                                    style={{
                                        width: '90%',
                                        height: '120px',
                                        padding: '1rem',
                                        fontSize: `1rem`,
                                        border: '1px solid var(--border-color)',
                                        borderRadius: '0.5rem',
                                        backgroundColor: 'var(--card-bg-color)',
                                        color: 'var(--text-color)',
                                        resize: 'vertical',
                                        fontFamily: 'inherit',
                                        lineHeight: '1.5'
                                    }}
                                />
                            </div>
                        </>
                    )}
                </div>

                {/* --- Analysis Start Buttons --- */}
                {!firstStageResult ? (
                    <div className="card" style={{ width: '100%', textAlign: 'center' }}>
                        <button
                            type="button"
                            onClick={handleFormSubmit}
                            disabled={isSubmitting || !selectedFile || !isConnected}
                            style={{
                                width: '100%',
                                fontSize: `${1.125 * fontSize}rem`,
                                padding: '1rem',
                                cursor: (isSubmitting || !selectedFile || !isConnected) ? 'not-allowed' : 'pointer',
                                backgroundColor: (isSubmitting || !selectedFile || !isConnected) ? 'var(--disabled-bg-color)' : 'var(--accent-color)',
                                color: (isSubmitting || !selectedFile || !isConnected) ? 'var(--disabled-text-color)' : 'white',
                                fontWeight: '600',
                                borderRadius: '0.5rem',
                                border: 'none',
                            }}
                        >
                            {isSubmitting ? T.submittingBtn : "Start Pre-Analysis"}
                        </button>
                    </div>
                ) : (
                    <div className="card" style={{ width: '100%', marginTop: '1.5rem', padding: '1.5rem', border: '2px solid var(--accent-color)' }}>
                        <h2 style={{ fontSize: '1.25rem', fontWeight: 'bold', marginBottom: '1rem' }}>Pre-Analysis Complete</h2>
                        <p style={{ color: 'var(--text-color-light)', marginBottom: '1rem' }}>
                            {firstStageResult.message}
                        </p>
                        {firstStageResult.failed_report_content && (
                            <div style={{ marginBottom: '1rem' }}>
                                <h3 style={{ fontWeight: '600', marginBottom: '0.5rem' }}>Crawling Failed List:</h3>
                                <MarkdownViewer content={firstStageResult.failed_report_content} />
                                <p style={{ fontSize: '0.875rem', color: 'var(--text-color-light)', marginTop: '0.5rem' }}>
                                    (Note) For failed papers, you can manually add the PDF to the `data/crawled_references` folder, clean up the filename if necessary, and then click the button below to continue the final analysis.
                                </p>
                            </div>
                        )}
                        <div style={{ marginBottom: '1.5rem', textAlign: 'left', backgroundColor: 'var(--subtle-bg)', padding: '1rem', borderRadius: '0.5rem', border: '1px solid var(--border-color)' }}>
                            <h3 style={{ fontSize: `${1 * fontSize}rem`, fontWeight: 'bold', marginBottom: '0.5rem' }}>AI Model Settings</h3>

                            {/* Mode Selection Tabs */}
                            <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem', borderBottom: '1px solid var(--border-color)' }}>
                                <button
                                    onClick={() => setModelSelectionMode('basic')}
                                    style={{
                                        padding: '0.5rem 1rem',
                                        background: 'none',
                                        border: 'none',
                                        borderBottom: modelSelectionMode === 'basic' ? '2px solid var(--accent-color)' : 'none',
                                        fontWeight: modelSelectionMode === 'basic' ? 'bold' : 'normal',
                                        cursor: 'pointer',
                                        color: 'var(--text-color)'
                                    }}
                                >
                                    Basic View
                                </button>
                                <button
                                    onClick={() => setModelSelectionMode('advanced')}
                                    style={{
                                        padding: '0.5rem 1rem',
                                        background: 'none',
                                        border: 'none',
                                        borderBottom: modelSelectionMode === 'advanced' ? '2px solid var(--accent-color)' : 'none',
                                        fontWeight: modelSelectionMode === 'advanced' ? 'bold' : 'normal',
                                        cursor: 'pointer',
                                        color: 'var(--text-color)'
                                    }}
                                >
                                    Advanced View
                                </button>
                            </div>

                            {/* Basic View Content */}
                            {modelSelectionMode === 'basic' && (
                                <div>
                                    <label style={{ display: 'flex', alignItems: 'center', cursor: 'pointer', fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color)' }}>
                                        <input
                                            type="checkbox"
                                            checked={useFastMode}
                                            onChange={(e) => setUseFastMode(e.target.checked)}
                                            style={{ marginRight: '0.5rem', width: '1.2rem', height: '1.2rem' }}
                                        />
                                        <span style={{ fontWeight: 'bold' }}>Use Fast Analysis Mode (Default)</span>
                                        <span style={{ marginLeft: '0.5rem', fontSize: '0.8rem', color: 'var(--text-color-light)' }}>(Uses PyPDF2 for faster processing)</span>
                                    </label>
                                </div>
                            )}

                            {/* Advanced View Content */}
                            {modelSelectionMode === 'advanced' && (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                                        <div>
                                            <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                                Reasoning Model (Agents)
                                            </label>
                                            <select
                                                value={reasoningModel}
                                                onChange={(e) => setReasoningModel(e.target.value)}
                                                style={{ width: '100%', padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid var(--border-color)', backgroundColor: 'var(--card-bg-color)', color: 'var(--text-color)' }}
                                            >
                                                <option value="gemini-2.5-flash">Gemini 2.5 Flash (Balanced - Recommended)</option>
                                                <option value="gemini-2.0-flash-thinking-exp">Gemini 2.0 Flash Thinking (Enhanced Reasoning)</option>
                                                <option value="gemini-2.5-pro">Gemini 2.5 Pro (High Intelligence)</option>
                                            </select>
                                        </div>
                                        <div>
                                            <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: '600', fontSize: `${0.875 * fontSize}rem` }}>
                                                Extraction Model (Tools)
                                            </label>
                                            <select
                                                value={extractionModel}
                                                onChange={(e) => setExtractionModel(e.target.value)}
                                                style={{ width: '100%', padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid var(--border-color)', backgroundColor: 'var(--card-bg-color)', color: 'var(--text-color)' }}
                                            >
                                                <option value="gemini-2.5-flash">Gemini 2.5 Flash (Fastest)</option>
                                                <option value="gemini-2.0-flash-exp">Gemini 2.0 Flash Exp</option>
                                                <option value="gemini-1.5-flash">Gemini 1.5 Flash</option>
                                            </select>
                                        </div>
                                    </div>

                                    <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '1rem' }}>
                                        <label style={{ display: 'flex', alignItems: 'center', cursor: 'pointer', fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color)' }}>
                                            <input
                                                type="checkbox"
                                                checked={useFastMode}
                                                onChange={(e) => setUseFastMode(e.target.checked)}
                                                style={{ marginRight: '0.5rem', width: '1.2rem', height: '1.2rem' }}
                                            />
                                            <span style={{ fontWeight: 'bold' }}>Use Fast Analysis Mode Strategy</span>
                                            <span style={{ marginLeft: '0.5rem', fontSize: '0.8rem', color: 'var(--text-color-light)' }}>(Skips deep PDF structure analysis)</span>
                                        </label>
                                    </div>
                                </div>
                            )}
                        </div>

                        <button
                            type="button"
                            onClick={handlePreAnalysisCheck}
                            disabled={isSubmitting}
                            style={{
                                width: '100%',
                                marginTop: '0.5rem',
                                fontSize: `${1.125 * fontSize}rem`,
                                padding: '1rem',
                                cursor: isSubmitting ? 'not-allowed' : 'pointer',
                                backgroundColor: isSubmitting ? 'var(--disabled-bg-color)' : 'var(--accent-color)',
                                color: isSubmitting ? 'var(--disabled-text-color)' : 'white',
                                fontWeight: '600',
                                borderRadius: '0.5rem',
                                border: 'none',
                            }}
                        >
                            {isSubmitting ? 'Analysis in Progress...' : 'Start Final Analysis'}
                        </button>
                    </div>
                )}

                {/* Status Display Section - Always Visible */}
                <div className="card" style={{ width: '100%', marginBottom: '1.5rem' }}>
                    <StatusDisplay statusHistory={statusHistory} />
                </div>

                <ServiceIntro fontSize={fontSize} />
            </div>
        </div>
    );
};

export default PDFUploadPage; 