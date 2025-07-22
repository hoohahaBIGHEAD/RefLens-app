import React, { useMemo } from 'react';
import { marked } from 'marked';
import { colorMap, validityMap, intentMap, priorityTypes, scoreColors } from '../constants';
import { FilterIcon } from './common';
import { T } from '../translations';


export const ReportItem = ({ reference, settings, isExpanded, onPaperFilter, fontSize = 1.0 }) => {
    const { authors, ref_id, ref_title, importance_assessment, intent_category, validity_assessment, summary, evidence, relevant_quotes_reference, intent_reasoning, validity_reasoning, importance_reasoning } = reference;
    const authorsShort = authors.slice(0, 1).join(', ') + (authors.length > 1 ? ' et al.' : '');
    const titleIdentifier = settings.titleFormat === 'author' ? `[${authorsShort}]` : `[${ref_id}]`;
    const scoreEmojiMap = { '1': '⚪️', '2': '🟢', '3': '🟡', '4': '🟠', '5': '🔴' };
    const visibleInfoBlocks = [settings.sections.intent && 'intent', settings.sections.validity && 'validity', settings.sections.importance && 'importance'].filter(Boolean);
    const handleFilterClick = (e) => { e.preventDefault(); e.stopPropagation(); onPaperFilter('paper', ref_title, ref_id); };

    return (
        <details className="report-item" open={isExpanded}>
            <summary style={{fontSize: `${1 * fontSize}rem`}}>
                <span style={{overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', paddingRight: '1rem', flexGrow: 1}}><b>{scoreEmojiMap[importance_assessment] || ''} {titleIdentifier}</b> {ref_title}</span>
                <div style={{display: 'flex', alignItems: 'center', flexShrink: 0, marginLeft: '1rem'}}>
                    <button onClick={handleFilterClick} className="p-1 rounded-full hover:bg-[--subtle-bg-hover] text-[--text-color-light] hover:text-[--text-color]" style={{padding: '0.25rem', borderRadius: '9999px', background: 'none', border: 'none', cursor: 'pointer'}} title={T.filterByPaper}>
                        <FilterIcon />
                    </button>
                    <span className="summary-arrow" style={{color: 'var(--text-color-light)', marginLeft: '0.5rem'}}>▶</span>
                </div>
            </summary>
            <div className="report-item-content">
                {visibleInfoBlocks.length > 0 && (
                    <div className="info-block-grid" style={{gridTemplateColumns: `repeat(${visibleInfoBlocks.length}, minmax(0, 1fr))`}}>
                        {visibleInfoBlocks.includes('intent') && <div className="info-block"> <h4 className="info-block-title" style={{fontSize: `${0.8 * fontSize}rem`}}>{T.intentCategory}</h4> <div className="info-block-content" style={{fontSize: `${1 * fontSize}rem`}}><span className="tag" style={{backgroundColor: colorMap.intent[intent_category], fontSize: `${0.875 * fontSize}rem`}}>{intentMap[intent_category] || intent_category}</span></div> <p className="info-block-reasoning" style={{fontSize: `${0.9 * fontSize}rem`}}>{intent_reasoning}</p> </div>}
                        {visibleInfoBlocks.includes('validity') && <div className="info-block"> <h4 className="info-block-title" style={{fontSize: `${0.8 * fontSize}rem`}}>{T.substantiationLevel}</h4> <div className="info-block-content" style={{fontSize: `${1 * fontSize}rem`}}><span className="tag" style={{backgroundColor: colorMap.validity[validity_assessment], fontSize: `${0.875 * fontSize}rem`}}>{validityMap[validity_assessment] || validity_assessment}</span></div> <p className="info-block-reasoning" style={{fontSize: `${0.9 * fontSize}rem`}}>{validity_reasoning}</p> </div>}
                        {visibleInfoBlocks.includes('importance') && <div className="info-block"> <h4 className="info-block-title" style={{fontSize: `${0.8 * fontSize}rem`}}>{T.importance}</h4> <div className="info-block-content" style={{fontSize: `${1 * fontSize}rem`}}><span className="tag" style={{backgroundColor: colorMap.importance[String(importance_assessment)], fontSize: `${0.875 * fontSize}rem`}}>{importance_assessment}</span></div> <p className="info-block-reasoning" style={{fontSize: `${0.9 * fontSize}rem`}}>{importance_reasoning}</p> </div>}
                    </div>
                )}
                <div style={{display: 'flex', flexDirection: 'column', gap: '1.5rem'}}>
                    {settings.sections.summary && <div> <h4 className="info-block-title" style={{marginBottom: '0.5rem', fontSize: `${0.8 * fontSize}rem`}}>{T.paperSummary}</h4> <p style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)'}}>{summary}</p> </div>}
                    {settings.sections.evidence && <div> <h4 className="info-block-title" style={{marginBottom: '0.5rem', fontSize: `${0.8 * fontSize}rem`}}>{T.coreEvidenceTitle}</h4> <p style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)', fontFamily: 'monospace'}}><em>"{evidence}"</em></p> </div>}
                    {settings.sections.relevant_quotes_reference && <div> <h4 className="info-block-title" style={{marginBottom: '0.5rem', fontSize: `${0.8 * fontSize}rem`}}>{T.relatedSentencesTitle}</h4> <ul style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)', listStyleType: 'disc', listStylePosition: 'inside', display: 'flex', flexDirection: 'column', gap: '0.5rem', fontFamily: 'monospace'}}> {relevant_quotes_reference.map((q, i) => <li key={i}>{q}</li>)} </ul> </div>}
                </div>
            </div>
        </details>
    );
};

export const DetailedAnalysis = ({ data, filter, settings, onPaperFilter, fontSize = 1.0 }) => {
    const groupedData = useMemo(() => {
        if (!data) return {};
        return data.reduce((acc, item) => {
            const sectionKey = `${item.section || 'Uncategorized'}||${item.citation}`;
            if (!acc[sectionKey]) acc[sectionKey] = [];
            acc[sectionKey].push(item);
            return acc;
        }, {});
    }, [data]);
    const formatCitation = (text) => ({ __html: marked.parseInline(String(text).replace(/\\(\[|]|\()/g, '$1')) });

    return (
        <div>
            {Object.keys(filter).length > 0 && (
                <div className="filter-info" style={{padding: '1rem', borderRadius: '0.5rem', marginBottom: '1.5rem', textAlign: 'center', display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center', alignItems: 'center'}}>
                    <strong style={{marginRight: '0.5rem', fontSize: `${1 * fontSize}rem`}}>{T.filterApplied}</strong>
                    {Object.entries(filter).map(([type, { value }]) => (
                         <span key={type} style={{backgroundColor: 'rgba(255,255,255,0.5)', fontSize: `${0.875 * fontSize}rem`, fontWeight: 500, padding: '0.25rem 0.75rem', borderRadius: '9999px'}}>
                             <span style={{textTransform: 'capitalize', fontWeight: 600}}>{T[type] || type}:</span> {value}
                         </span>
                    ))}
                </div>
            )}
            {Object.entries(groupedData).map(([key, references], index) => {
                const [sectionName, citationText] = key.split('||');
                return (
                    <div key={`${key}-${index}`} style={{marginBottom: '2rem'}}>
                        <div className="citation-block">
                            <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)', marginBottom: '0.25rem'}}>{T.citationSentence} ({T.section}: {sectionName})</p>
                            <div style={{fontFamily: 'monospace', fontSize: `${0.875 * fontSize}rem`}} dangerouslySetInnerHTML={formatCitation(citationText)} />
                        </div>
                        {references.map((ref, refIndex) => <ReportItem key={`${ref.ref_id}-${refIndex}`} reference={ref} settings={settings} isExpanded={settings.expandAll} onPaperFilter={onPaperFilter} fontSize={fontSize} />)}
                    </div>
                );
            })}
        </div>
    );
};

export const ReferenceAnalysisItem = ({ analysis, settings, isExpanded, fontSize = 1.0 }) => {
    const { paperTitle, background_priority_score, method_priority_score, result_comparison_priority_score, totalScore, user_specific_guidance, key_sections_to_read, potential_issues, background_priority_reasoning, method_priority_reasoning, result_comparison_priority_reasoning } = analysis;
    
    return (
        <details className="report-item" open={isExpanded} style={{marginBottom: '1rem'}}>
            <summary style={{fontSize: `${1 * fontSize}rem`}}>
                <span style={{overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', paddingRight: '1rem', flexGrow: 1}}>
                    <b>{paperTitle}</b>
                </span>
                <div style={{display: 'flex', alignItems: 'center', flexShrink: 0, marginLeft: '1rem', gap: '0.5rem'}}>
                    <span style={{fontSize: `${0.875 * fontSize}rem`, fontWeight: 600, color: 'var(--text-color-light)'}}>Total: {totalScore}</span>
                    <span className="summary-arrow" style={{color: 'var(--text-color-light)', marginLeft: '0.5rem'}}>▶</span>
                </div>
            </summary>
            <div className="report-item-content">
                {/* 우선순위 점수들과 reasoning */}
                {settings.sections.priorityAnalysis && (
                    <div style={{display: 'flex', flexDirection: 'column', gap: '1.5rem', marginBottom: '1.5rem'}}>
                        <h3 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 600, marginBottom: '1rem', color: 'var(--text-color)', borderBottom: '2px solid var(--border-color)', paddingBottom: '0.5rem'}}>{T.priorityAnalysis}</h3>
                        
                        {/* Background Priority */}
                        <div style={{padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.5rem', border: '1px solid var(--border-color)'}}>
                            <div style={{display: 'flex', alignItems: 'center', marginBottom: '0.75rem'}}>
                                <h4 style={{fontSize: `${1 * fontSize}rem`, fontWeight: 600, color: priorityTypes.background.color, marginRight: '0.5rem'}}>{priorityTypes.background.label}</h4>
                                <div style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', color: scoreColors[background_priority_score]}}>{background_priority_score}</div>
                            </div>
                            <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)', lineHeight: 1.6}}>{background_priority_reasoning}</p>
                        </div>

                        {/* Method Priority */}
                        <div style={{padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.5rem', border: '1px solid var(--border-color)'}}>
                            <div style={{display: 'flex', alignItems: 'center', marginBottom: '0.75rem'}}>
                                <h4 style={{fontSize: `${1 * fontSize}rem`, fontWeight: 600, color: priorityTypes.method.color, marginRight: '0.5rem'}}>{priorityTypes.method.label}</h4>
                                <div style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', color: scoreColors[method_priority_score]}}>{method_priority_score}</div>
                            </div>
                            <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)', lineHeight: 1.6}}>{method_priority_reasoning}</p>
                        </div>

                        {/* Result Comparison Priority */}
                        <div style={{padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.5rem', border: '1px solid var(--border-color)'}}>
                            <div style={{display: 'flex', alignItems: 'center', marginBottom: '0.75rem'}}>
                                <h4 style={{fontSize: `${1 * fontSize}rem`, fontWeight: 600, color: priorityTypes.result.color, marginRight: '0.5rem'}}>{priorityTypes.result.label}</h4>
                                <div style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', color: scoreColors[result_comparison_priority_score]}}>{result_comparison_priority_score}</div>
                            </div>
                            <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)', lineHeight: 1.6}}>{result_comparison_priority_reasoning}</p>
                        </div>
                    </div>
                )}

                {/* 분석 섹션들 */}
                <div style={{display: 'flex', flexDirection: 'column', gap: '1.5rem'}}>
                    {settings.sections.userGuidance && (
                        <div>
                            <h4 style={{fontSize: `${1.125 * fontSize}rem`, fontWeight: 600, marginBottom: '0.5rem', color: 'var(--text-color)', borderBottom: '2px solid var(--border-color)', paddingBottom: '0.5rem'}}>{T.userGuidance}</h4>
                            <p style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)', lineHeight: 1.6}}>{user_specific_guidance}</p>
                        </div>
                    )}
                    
                    {settings.sections.keySections && (
                        <div>
                            <h4 style={{fontSize: `${1.125 * fontSize}rem`, fontWeight: 600, marginBottom: '0.5rem', color: 'var(--text-color)', borderBottom: '2px solid var(--border-color)', paddingBottom: '0.5rem'}}>{T.keySections}</h4>
                            <ul style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)', listStyleType: 'disc', listStylePosition: 'inside', display: 'flex', flexDirection: 'column', gap: '0.5rem'}}>
                                {key_sections_to_read.map((section, index) => <li key={index}>{section}</li>)}
                            </ul>
                        </div>
                    )}
                    
                    {settings.sections.potentialIssues && (
                        <div>
                            <h4 style={{fontSize: `${1.125 * fontSize}rem`, fontWeight: 600, marginBottom: '0.5rem', color: 'var(--text-color)', borderBottom: '2px solid var(--border-color)', paddingBottom: '0.5rem'}}>{T.potentialIssues}</h4>
                            <ul style={{fontSize: `${0.875 * fontSize}rem`, padding: '1rem', backgroundColor: 'var(--subtle-bg)', borderRadius: '0.375rem', border: '1px solid var(--border-color)', listStyleType: 'disc', listStylePosition: 'inside', display: 'flex', flexDirection: 'column', gap: '0.5rem'}}>
                                {potential_issues.map((issue, index) => <li key={index}>{issue}</li>)}
                            </ul>
                        </div>
                    )}
                </div>
            </div>
            </details>
    );
}; 