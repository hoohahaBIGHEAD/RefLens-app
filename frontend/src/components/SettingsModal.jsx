import React from 'react';
import { T } from '../translations';

const SettingsModal = ({ isOpen, onClose, settings, onSettingsChange }) => {
    if (!isOpen) return null;
    const handleSectionChange = (key, value) => { onSettingsChange({ ...settings, sections: { ...settings.sections, [key]: value } }); };
    
    // Check if the current settings are for reference-level analysis
    const isReferenceSettings = settings.sections.hasOwnProperty('priorityAnalysis');
    
    return (
        <div style={{position: 'fixed', inset: 0, zIndex: 50, backgroundColor: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center'}} onClick={onClose}>
            <div className="card" style={{width: '100%', maxWidth: '28rem', position: 'relative'}} onClick={(e) => e.stopPropagation()}>
                <button onClick={onClose} style={{position: 'absolute', top: '1rem', right: '1rem', color: 'var(--text-color-light)', background: 'none', border: 'none', cursor: 'pointer'}}>
                     <svg xmlns="http://www.w3.org/2000/svg" style={{height: '1.5rem', width: '1.5rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12"></path></svg>
                </button>
                <h2 style={{fontSize: '1.25rem', fontWeight: 'bold', marginBottom: '1.5rem'}}>{T.settingsTitle}</h2>
                <div style={{display: 'flex', flexDirection: 'column', gap: '0.75rem'}}>
                    <div style={{display: 'flex', alignItems: 'center'}}>
                        <input type="checkbox" id="setting-expandAll" checked={settings.expandAll} onChange={(e) => onSettingsChange({ ...settings, expandAll: e.target.checked })} style={{width: '1rem', height: '1rem'}} />
                        <label htmlFor="setting-expandAll" style={{marginLeft: '0.75rem', fontSize: '0.875rem', fontWeight: 500}}>{settings.expandAll ? T.collapseAll : T.expandAll}</label>
                    </div>
                    
                    {!isReferenceSettings && (
                    <div style={{paddingTop: '0.75rem', marginTop: '0.75rem', borderTop: '1px solid var(--border-color)'}}>
                        <label style={{display: 'block', fontSize: '0.875rem', fontWeight: 500, marginBottom: '0.5rem'}}>{T.titleFormat}</label>
                        <div style={{display: 'flex', gap: '1rem'}}>
                            <div style={{display: 'flex', alignItems: 'center'}}>
                                <input id="setting-title-author" name="titleFormat" type="radio" value="author" checked={settings.titleFormat === 'author'} onChange={(e) => onSettingsChange({ ...settings, titleFormat: e.target.value })} style={{width: '1rem', height: '1rem'}} />
                                <label htmlFor="setting-title-author" style={{marginLeft: '0.75rem', fontSize: '0.875rem', fontWeight: 500}}>{T.author}</label>
                            </div>
                            <div style={{display: 'flex', alignItems: 'center'}}>
                                <input id="setting-title-ref_id" name="titleFormat" type="radio" value="ref_id" checked={settings.titleFormat === 'ref_id'} onChange={(e) => onSettingsChange({ ...settings, titleFormat: e.target.value })} style={{width: '1rem', height: '1rem'}} />
                                <label htmlFor="setting-title-ref_id" style={{marginLeft: '0.75rem', fontSize: '0.875rem', fontWeight: 500}}>{T.refId}</label>
                            </div>
                        </div>
                    </div>
                    )}
                    
                    <div style={{paddingTop: '0.75rem', marginTop: '0.75rem', borderTop: '1px solid var(--border-color)'}}>
                        <label style={{display: 'block', fontSize: '0.875rem', fontWeight: 500, marginBottom: '0.5rem'}}>
                            {isReferenceSettings ? T.toggleSections : 'Toggle Sections'}
                        </label>
                        <div style={{display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '0.5rem'}}>
                        {Object.keys(settings.sections).map(key => (
                                <div key={key} style={{display: 'flex', alignItems: 'center'}}>
                                <input type="checkbox" id={`setting-section-${key}`} checked={settings.sections[key]} onChange={(e) => handleSectionChange(key, e.target.checked)} style={{width: '1rem', height: '1rem'}} />
                                    <label htmlFor={`setting-section-${key}`} style={{marginLeft: '0.75rem', fontSize: '0.875rem', fontWeight: 500}}>
                                        {isReferenceSettings ? (
                                            key === 'priorityAnalysis' ? T.priorityAnalysis :
                                            key === 'userGuidance' ? T.userGuidance :
                                            key === 'keySections' ? T.keySections :
                                            key === 'potentialIssues' ? T.potentialIssues :
                                            key
                                        ) : (
                                            key === 'intent' ? T.intentAnalysis :
                                            key === 'validity' ? T.validityAnalysis :
                                            key === 'importance' ? T.importanceAnalysis :
                                            key === 'summary' ? T.paperSummary :
                                            key === 'evidence' ? T.coreEvidence :
                                            key === 'relevant_quotes_reference' ? T.relevantQuotes :
                                            key
                                        )}
                                    </label>
                            </div>
                        ))}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default SettingsModal; 