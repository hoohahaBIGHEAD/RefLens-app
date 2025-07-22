import React, { useState, useRef } from 'react';
import { T } from '../translations';

const FileUpload = ({ onFileUpload, fontSize = 1.0 }) => {
    const [fileName, setFileName] = useState('');
    const fileInputRef = useRef(null);

    const handleFileChange = (event) => {
        const file = event.target.files[0];
        if (file) {
            setFileName(`${T.selectedFile} ${file.name}`);
            const reader = new FileReader();
            reader.onload = (e) => {
                try {
                    const data = JSON.parse(e.target.result);
                    onFileUpload(data);
                } catch (error) {
                    alert(T.jsonParseError);
                    console.error("JSON Parsing Error:", error);
                    setFileName('');
                }
            };
            reader.readAsText(file);
        }
    };

    return (
        <div className="card" style={{textAlign: 'center', marginBottom: '2rem', maxWidth: '32rem', margin: 'auto'}}>
            <h2 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem'}}>{T.uploadTitle}</h2>
            <input type="file" ref={fileInputRef} style={{display: 'none'}} accept=".json" onChange={handleFileChange} />
            <button onClick={() => fileInputRef.current.click()} className="btn" style={{fontSize: `${1 * fontSize}rem`}}>
                {T.uploadLabel}
            </button>
            {fileName && <p style={{color: 'var(--text-color-light)', marginTop: '0.75rem', fontSize: `${0.875 * fontSize}rem`}}>{fileName}</p>}
        </div>
    );
};

export default FileUpload; 