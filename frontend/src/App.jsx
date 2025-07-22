import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useTheme } from './hooks/useTheme';
import { useFontSize } from './hooks/useFontSize';
import { T } from './translations';
import { initialSettings, initialReferenceSettings } from './constants';
import PDFUploadPage from './components/PDFUploadPage';
import StickyControls from './components/StickyControls';
import Header from './components/Header';
import FileUpload from './components/FileUpload';
import UserCriteriaPanel from './components/UserCriteriaPanel';
import StatsPanel from './components/StatsPanel';
import { DetailedAnalysis, ReferenceAnalysisItem } from './components/reports';
import ReferenceStatsPanel from './components/ReferenceStatsPanel';
import SettingsModal from './components/SettingsModal';

const MAIN_UPLOAD = true;

export default function App() {
    const { fontSize, handleFontSizeIncrease, handleFontSizeDecrease, handleFontSizeReset } = useFontSize();
    const [theme, handleThemeToggle] = useTheme();
    
    const [fullData, setFullData] = useState(null);
    const [metadata, setMetadata] = useState(null);
    const [activeFilters, setActiveFilters] = useState({});
    const [settings, setSettings] = useState(initialSettings);
    const [isModalOpen, setIsModalOpen] = useState(false);
    
    // View mode and paper-level analysis
    const [viewMode, setViewMode] = useState('sentence');
    const [reportData, setReportData] = useState(null);
    const [referenceMetadata, setReferenceMetadata] = useState(null);
    const [referenceActiveFilters, setReferenceActiveFilters] = useState({});
    const [referenceSettings, setReferenceSettings] = useState(initialReferenceSettings);
    const [sortOrder, setSortOrder] = useState('desc');

    // PDF upload page control
    const [showUploadPage, setShowUploadPage] = useState(MAIN_UPLOAD);
    
    // ref for additional file uploads
    const additionalFileInputRef = React.useRef(null);

    useEffect(() => {
    if (!MAIN_UPLOAD) {
        const fetchDataFromBackend = async () => {
            console.log("Starting backend API call...");
            try {
                const response = await fetch("http://localhost:8000/api/report");
                const data = await response.json();
                console.log("Successfully received data from backend:", data);

                const citationData = data.processed_citations;
                const referenceData = data.reference_analyses;

                if (citationData && citationData.metadata && citationData.results) {
                    setMetadata(citationData.metadata);
                    setFullData(citationData.results);
                    setActiveFilters({});
                }

                if (referenceData && referenceData.metadata && referenceData.reference_analyses) {
                    setReferenceMetadata(referenceData.metadata);
                    const transformedData = Object.entries(referenceData.reference_analyses).map(([paperTitle, analysis]) => ({
                        paperTitle,
                        ...analysis,
                        totalScore: (analysis.background_priority_score || 0) + 
                                    (analysis.method_priority_score || 0) + 
                                    (analysis.result_comparison_priority_score || 0)
                    }));
                    setReportData(transformedData);
                    setReferenceActiveFilters({});
                }

            } catch (error) {
                console.error('Error calling backend API:', error);
                alert("Failed to fetch data from the backend server. Please ensure the backend server is running and CORS settings are correct.");
            }
        };
        fetchDataFromBackend();
        }
    }, []);

    const handleAnalysisComplete = useCallback((analysisData) => {
        console.log("=== Received full data from backend ===", analysisData);
        
        if (!analysisData) {
            console.error("No data received from backend");
            alert("Did not receive data from the backend.");
            setShowUploadPage(false); 
            return;
        }

        const citationData = analysisData.sentence_verification_analysis;
        const referenceData = analysisData.reference_verification_analysis;
        
        console.log("=== Citation Data ===", citationData);
        console.log("=== Reference Data ===", referenceData);

        // Process Citation data (more flexible validation)
        if (citationData && citationData.metadata && citationData.results) {
            console.log("Citation data loaded successfully.");
            setMetadata(citationData.metadata);
            setFullData(citationData.results);
            setActiveFilters({});
        } else {
            console.warn("Citation data is missing or in an invalid format:", citationData);
        }

        // Process Reference data (more flexible validation)
        if (referenceData) {
            console.log("Checking reference data...");
            
            // Check for various possible structures
            let actualReferenceAnalyses = null;
            
            if (referenceData.reference_analyses) {
                actualReferenceAnalyses = referenceData.reference_analyses;
                console.log("Reference analyses found in referenceData.reference_analyses");
            } else if (referenceData.metadata && referenceData.reference_analyses) {
                actualReferenceAnalyses = referenceData.reference_analyses;
                console.log("Reference analyses found with metadata");
            } else if (typeof referenceData === 'object' && !referenceData.metadata) {
                // Case where it is a direct reference_analyses object
                actualReferenceAnalyses = referenceData;
                console.log("Reference data appears to be direct reference_analyses object");
            }
            
            if (actualReferenceAnalyses && typeof actualReferenceAnalyses === 'object') {
                console.log("Starting reference data transformation:", actualReferenceAnalyses);
                
                setReferenceMetadata(referenceData.metadata || {
                    paper_name: "Unknown",
                    analysis_timestamp: new Date().toISOString(),
                    total_references: Object.keys(actualReferenceAnalyses).length
                });
                
                const transformedData = Object.entries(actualReferenceAnalyses).map(([paperTitle, analysis]) => ({
                    paperTitle,
                    ...analysis,
                    totalScore: (analysis.background_priority_score || 0) + 
                                (analysis.method_priority_score || 0) + 
                                (analysis.result_comparison_priority_score || 0)
                }));
                
                console.log("Transformed Reference Data:", transformedData);
                setReportData(transformedData);
                setReferenceActiveFilters({});
                console.log("Reference data loaded successfully.");
            } else {
                console.warn("Could not find reference analysis data:", referenceData);
            }
        } else {
            console.warn("Reference data is missing:", referenceData);
        }
        
        // Switch view if at least one data type is successful
        if ((citationData && citationData.results) || (referenceData && Object.keys(referenceData).length > 0)) {
            console.log("Data loading complete, switching view.");
            setShowUploadPage(false);
        } else {
            alert("Analysis complete, but no data to display. Please check the backend logs.");
        }
    }, []);

    const handleFileUpload = useCallback((data, isAdditional = false) => {
        // Sentence analysis file
        if (data.metadata && data.results) {
            if (isAdditional && fullData) {
                alert('Sentence analysis is already loaded.');
                return;
            }
            setMetadata(data.metadata);
            setFullData(data.results);
            setActiveFilters({});
            setViewMode('sentence'); // Always switch to the uploaded view
            if (!isAdditional) setShowUploadPage(false);
            console.log(`${isAdditional ? 'Additional' : 'Initial'} sentence analysis data loaded.`);
        } 
        // Reference analysis file
        else if (data.metadata && data.reference_analyses) {
            if (isAdditional && reportData) {
                alert('Reference analysis is already loaded.');
                return;
            }
            setReferenceMetadata(data.metadata);
            const transformedData = Object.entries(data.reference_analyses).map(([paperTitle, analysis]) => ({
                paperTitle, ...analysis,
                totalScore: (analysis.background_priority_score || 0) + (analysis.method_priority_score || 0) + (analysis.result_comparison_priority_score || 0)
            }));
            setReportData(transformedData);
            setReferenceActiveFilters({});
            setViewMode('paper'); // Always switch to the uploaded view
            if (!isAdditional) setShowUploadPage(false);
            console.log(`${isAdditional ? 'Additional' : 'Initial'} reference analysis data loaded.`);
        } 
        // Invalid file
        else {
            alert(T.invalidJsonFormat);
        }
    }, [fullData, reportData]);

    const handleFileChange = (event, isAdditional) => {
        const file = event.target.files[0];
        if (!file) return;

        if (file.type !== "application/json") {
            alert(T.jsonFilesOnlyAlert);
            return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const data = JSON.parse(e.target.result);
                handleFileUpload(data, isAdditional);
            } catch (error) {
                console.error("JSON parsing error:", error);
                alert(T.jsonParseError);
            }
        };
        reader.readAsText(file);
        event.target.value = null; 
    };

    const filteredData = useMemo(() => {
        if (!fullData) return [];
        const filterKeys = Object.keys(activeFilters);
        if (filterKeys.length === 0) return fullData;
        return fullData.filter(d => filterKeys.every(type => {
            const filter = activeFilters[type];
            if (!filter) return true;
            switch (type) {
                case 'validity': return d.validity_assessment === filter.key;
                case 'intent': return d.intent_category === filter.key;
                case 'importance': return d.importance_assessment == filter.key;
                case 'paper': return d.ref_id === filter.key;
                default: return true;
            }
        }));
    }, [fullData, activeFilters]);
    
    const displayStats = useMemo(() => {
        const newStats = { validity: {}, intent: {}, importance: {} };
        (filteredData || []).forEach(item => {
            newStats.validity[item.validity_assessment] = (newStats.validity[item.validity_assessment] || 0) + 1;
            newStats.intent[item.intent_category] = (newStats.intent[item.intent_category] || 0) + 1;
            newStats.importance[item.importance_assessment] = (newStats.importance[item.importance_assessment] || 0) + 1;
        });
        return newStats;
    }, [filteredData]);

    const handleFilter = useCallback((type, value, key) => {
        setActiveFilters(prev => {
            const newFilters = {...prev};
            if (prev[type]?.key === key) delete newFilters[type];
            else newFilters[type] = { value, key };
            return newFilters;
        });
    }, []);

    const handleResetFilter = useCallback(() => setActiveFilters({}), []);

    const processedReferenceData = useMemo(() => {
        if (!reportData) return [];
        const filtered = Object.keys(referenceActiveFilters).length === 0 ? reportData : reportData.filter(item => {
                return Object.entries(referenceActiveFilters).every(([type, score]) => {
                    if (type === 'background') return item.background_priority_score == score;
                    if (type === 'method') return item.method_priority_score == score;
                    if (type === 'result') return item.result_comparison_priority_score == score;
                    return true;
                });
            });
        const sorted = [...filtered];
        sorted.sort((a, b) => sortOrder === 'asc' ? a.totalScore - b.totalScore : b.totalScore - a.totalScore);
        return sorted;
    }, [reportData, referenceActiveFilters, sortOrder]);

    const referenceDisplayStats = useMemo(() => {
        const stats = { background: {}, method: {}, result: {} };
        (processedReferenceData || []).forEach(item => {
            stats.background[item.background_priority_score] = (stats.background[item.background_priority_score] || 0) + 1;
            stats.method[item.method_priority_score] = (stats.method[item.method_priority_score] || 0) + 1;
            stats.result[item.result_comparison_priority_score] = (stats.result[item.result_comparison_priority_score] || 0) + 1;
        });
        return stats;
    }, [processedReferenceData]);

    const handleReferenceFilter = useCallback((type, score) => {
        setReferenceActiveFilters(prev => {
            const newFilters = { ...prev };
            if (newFilters[type] == score) delete newFilters[type];
            else newFilters[type] = score;
            return newFilters;
        });
    }, []);

    const handleReferenceResetFilter = useCallback(() => setReferenceActiveFilters({}), []);

    const handleReturnToUpload = useCallback(() => {
        // Reset all states to their initial values
        setFullData(null);
        setMetadata(null);
        setActiveFilters({});
        setSettings(initialSettings);
        
        setViewMode('sentence');
        setReportData(null);
        setReferenceMetadata(null);
        setReferenceActiveFilters({});
        setReferenceSettings(initialReferenceSettings);
        setSortOrder('desc');

        // Show the upload page
        setShowUploadPage(true);
    }, []);

    const isReportLoaded = !!fullData;
    const isReferenceReportLoaded = !!reportData;

    if (showUploadPage) {
        return <PDFUploadPage 
            onAnalysisComplete={handleAnalysisComplete} 
            onFileChange={handleFileChange}
            theme={theme} 
            onThemeToggle={handleThemeToggle}
            onFontSizeIncrease={handleFontSizeIncrease}
            onFontSizeDecrease={handleFontSizeDecrease}
            onFontSizeReset={handleFontSizeReset}
            fontSize={fontSize}
            setShowUploadPage={setShowUploadPage}
            setMetadata={setMetadata}
            setFullData={setFullData}
            setActiveFilters={setActiveFilters}
            setReferenceMetadata={setReferenceMetadata}
            setReportData={setReportData}
            setReferenceActiveFilters={setReferenceActiveFilters}
        />;
    }

    return (
        <>
            <StickyControls 
                onThemeToggle={handleThemeToggle}
                onSettingsClick={() => setIsModalOpen(true)}
                theme={theme}
                isReportLoaded={isReportLoaded || isReferenceReportLoaded}
                onReturnToUpload={handleReturnToUpload}
                onFontSizeIncrease={handleFontSizeIncrease}
                onFontSizeDecrease={handleFontSizeDecrease}
                onFontSizeReset={handleFontSizeReset}
                fontSize={fontSize}
            />
            {/* Hidden file input for additional uploads */}
            <input
                type="file"
                ref={additionalFileInputRef}
                onChange={(e) => handleFileChange(e, true)}
                style={{ display: 'none' }}
                accept=".json"
            />
            <div style={{maxWidth: '1536px', margin: 'auto', padding: '2rem'}}>
                {(isReportLoaded || isReferenceReportLoaded) && (
                    <div style={{display: 'flex', gap: '0.5rem', marginBottom: '2rem', justifyContent: 'center'}}>
                        {isReportLoaded && (
                            <button onClick={() => setViewMode('sentence')} className={`btn ${viewMode === 'sentence' ? 'active' : ''}`} style={{ backgroundColor: viewMode === 'sentence' ? 'var(--accent-color)' : 'var(--card-bg-color)', color: viewMode === 'sentence' ? 'white' : 'var(--text-color)', border: '1px solid var(--border-color)', padding: '0.75rem 1.5rem', fontSize: `${1 * fontSize}rem` }}>
                            {T.sentenceLevel}
                        </button>
                        )}
                        {isReferenceReportLoaded && (
                            <button onClick={() => setViewMode('paper')} className={`btn ${viewMode === 'paper' ? 'active' : ''}`} style={{ backgroundColor: viewMode === 'paper' ? 'var(--accent-color)' : 'var(--card-bg-color)', color: viewMode === 'paper' ? 'white' : 'var(--text-color)', border: '1px solid var(--border-color)', padding: '0.75rem 1.5rem', fontSize: `${1 * fontSize}rem` }}>
                            {T.paperLevel}
                        </button>
                        )}
                        {/* Show upload button if one of the reports is missing */}
                        {(isReportLoaded && !isReferenceReportLoaded) || (!isReportLoaded && isReferenceReportLoaded) ? (
                            <button onClick={() => additionalFileInputRef.current.click()} className="btn" style={{ backgroundColor: 'var(--subtle-bg)', color: 'var(--text-color)', border: '1px solid var(--border-color)', padding: '0.75rem 1.5rem', fontSize: `${1 * fontSize}rem` }}>
                                Upload {isReportLoaded ? 'Reference' : 'Sentence'} Report
                            </button>
                        ) : null}
                    </div>
                )}

                <Header 
                    title={viewMode === 'sentence' ? (isReportLoaded && metadata?.paper_name ? metadata.paper_name : T.reportTitle) : (isReferenceReportLoaded && referenceMetadata?.paper_name ? referenceMetadata.paper_name : T.paperLevel)} 
                    subtitle={viewMode === 'sentence' ? (!isReportLoaded ? T.reportSubtitle : null) : (isReferenceReportLoaded && referenceMetadata ? `User: ${referenceMetadata.target_audience} (${referenceMetadata.user_level})` : "Reference Priority Analysis Results")} 
                    fontSize={fontSize}
                />

                {viewMode === 'sentence' ? (
                    !isReportLoaded ? (
                        <FileUpload onFileUpload={handleFileUpload} fontSize={fontSize} />
                    ) : (
                        <>
                            {metadata?.user_evaluation_criteria && (<UserCriteriaPanel criteria={metadata.user_evaluation_criteria} fontSize={fontSize} />)}
                            <div className="main-grid" style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '2rem' }}>
                                <StatsPanel stats={displayStats} onChartClick={handleFilter} onResetFilter={handleResetFilter} filter={activeFilters} metadata={metadata} theme={theme} totalCount={fullData.length} filteredCount={filteredData?.length || 0} fontSize={fontSize} />
                                <DetailedAnalysis data={filteredData} filter={activeFilters} settings={settings} onPaperFilter={handleFilter} fontSize={fontSize} />
                            </div>
                        </>
                    )
                ) : (
                    !isReferenceReportLoaded ? (
                        <div className="card" style={{textAlign: 'center', marginBottom: '2rem', maxWidth: '32rem', margin: 'auto'}}>
                            <h2 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem'}}>Loading Reference Analysis Data...</h2>
                        </div>
                    ) : (
                    <div className="main-grid" style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '2rem' }}>
                        <ReferenceStatsPanel stats={referenceDisplayStats} onChartClick={handleReferenceFilter} onResetFilter={handleReferenceResetFilter} filter={referenceActiveFilters} totalCount={reportData.length} filteredCount={processedReferenceData.length} theme={theme} sortOrder={sortOrder} setSortOrder={setSortOrder} fontSize={fontSize} />
                            <div>
                                {Object.keys(referenceActiveFilters).length > 0 && (
                                    <div style={{padding: '1rem', borderRadius: '0.5rem', marginBottom: '1.5rem', textAlign: 'center', display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center', alignItems: 'center', backgroundColor: 'var(--subtle-bg)', border: '1px solid var(--border-color)'}}>
                                        <strong style={{marginRight: '0.5rem', fontSize: `${1 * fontSize}rem`}}>{T.filterApplied}</strong>
                                        {Object.entries(referenceActiveFilters).map(([type, score]) => (
                                            <span key={type} style={{backgroundColor: 'var(--card-bg-color)', fontSize: `${0.875 * fontSize}rem`, fontWeight: 500, padding: '0.25rem 0.75rem', borderRadius: '9999px', border: '1px solid var(--border-color)'}}>
                                            <span style={{textTransform: 'capitalize', fontWeight: 600, color: 'var(--accent-color)'}}>{type}:</span> <strong>{score}</strong>
                                            </span>
                                        ))}
                                    </div>
                                )}
                                {processedReferenceData.map((analysis, index) => (
                                <ReferenceAnalysisItem key={index} analysis={analysis} settings={referenceSettings} isExpanded={referenceSettings.expandAll} fontSize={fontSize} />
                                ))}
                            </div>
                    </div>
                    )
                )}
            </div>
            
            <SettingsModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} settings={viewMode === 'sentence' ? settings : referenceSettings} onSettingsChange={viewMode === 'sentence' ? setSettings : setReferenceSettings} />
        </>
    );
}