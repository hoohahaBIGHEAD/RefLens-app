import React, { useRef } from 'react';
import { T } from '../translations';

const PDFUploadComponent = ({ onFileSelect, selectedFile, isAnalyzing, fontSize = 1.0 }) => {
    const fileInputRef = useRef(null);

    const handleFileChange = (event) => {
        const file = event.target.files[0];
        if (file && file.type === "application/pdf") {
            onFileSelect(file);
        } else if (file) {
            alert(T.pdfOnlyAlert);
        }
    };
    
    const handleDragOver = (event) => {
        event.preventDefault();
        event.currentTarget.style.borderColor = 'var(--accent-color)';
        event.currentTarget.style.backgroundColor = 'var(--subtle-bg)';
    };
    
    const handleDragLeave = (event) => {
        event.preventDefault();
        event.currentTarget.style.borderColor = 'var(--border-color)';
        event.currentTarget.style.backgroundColor = 'var(--card-bg-color)';
    };

    const handleDrop = (event) => {
        event.preventDefault();
        event.currentTarget.style.borderColor = 'var(--border-color)';
        event.currentTarget.style.backgroundColor = 'var(--card-bg-color)';
        const file = event.dataTransfer.files[0];
        if (file && file.type === "application/pdf") {
            onFileSelect(file);
        } else {
            alert(T.pdfOnlyAlert);
        }
    };

    return (
        <div className="card" style={{
            backgroundColor: 'var(--card-bg-color)',
            borderRadius: '0.75rem',
            padding: '2rem',
            border: '1px solid var(--border-color)',
            boxShadow: 'var(--shadow-lg)',
            transition: 'background-color 0.3s, border-color 0.3s',
            width: '100%',
            marginBottom: '1.5rem',
        }}>
            <div 
                style={{
                    border: '2px dashed var(--border-color)',
                    borderRadius: '0.5rem',
                    padding: '2.5rem',
                    textAlign: 'center',
                    transition: 'border-color 0.3s, background-color 0.3s',
                    marginBottom: '1.5rem',
                    cursor: 'pointer'
                }}
                onClick={() => fileInputRef.current.click()}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
            >
                <input 
                    type="file" 
                    ref={fileInputRef} 
                    accept=".pdf" 
                    name="attachment"
                    onChange={handleFileChange} 
                    style={{ display: 'none' }}
                />
                <div style={{ display: 'flex', justifyContent: 'center', marginBottom: '1rem' }}>
                    <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" fill="none" viewBox="0 0 24 24" stroke="var(--accent-color)" strokeWidth="1.5">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                </div>
                <p style={{ fontWeight: '600', marginBottom: '0.25rem', fontSize: `${1 * fontSize}rem` }}>{T.dragDropText}</p>
                <p style={{ color: 'var(--text-color-light)', fontSize: `${0.875 * fontSize}rem` }}>{T.orText}</p>
                <button 
                    type="button" 
                    onClick={(e) => { e.stopPropagation(); fileInputRef.current.click(); }}
                    style={{ 
                        marginTop: '1rem', 
                        backgroundColor: 'transparent', 
                        color: 'var(--accent-color)', 
                        border: '1px solid var(--accent-color)',
                        padding: '0.75rem 1.75rem',
                        fontWeight: '600',
                        borderRadius: '0.5rem',
                        transition: 'background-color 0.2s, transform 0.1s, box-shadow 0.2s',
                        cursor: 'pointer',
                        fontSize: `${1 * fontSize}rem`
                    }}
                    onMouseEnter={(e) => {
                        e.target.style.backgroundColor = 'var(--accent-color)';
                        e.target.style.color = 'white';
                        e.target.style.transform = 'translateY(-2px)';
                    }}
                    onMouseLeave={(e) => {
                        e.target.style.backgroundColor = 'transparent';
                        e.target.style.color = 'var(--accent-color)';
                        e.target.style.transform = 'translateY(0px)';
                    }}
                >
                    {T.browseFilesBtn}
                </button>
            </div>
            {selectedFile && (
                <div style={{ textAlign: 'center', marginBottom: '1.5rem', color: 'var(--text-color-light)', fontSize: `${0.9 * fontSize}rem` }}>
                    <p><strong>{T.selectedFileText}</strong> {selectedFile.name}</p>
                </div>
            )}
        </div>
    );
};

export default PDFUploadComponent; 