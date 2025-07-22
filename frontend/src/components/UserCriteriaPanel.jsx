import React from 'react';

const UserCriteriaPanel = ({ criteria, fontSize = 1.0 }) => (
    <div className="card" style={{marginBottom: '2rem'}}>
        <h2 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem', display: 'flex', alignItems: 'center'}}>
            📝 User Evaluation Criteria
        </h2>
        <div style={{
            backgroundColor: 'var(--subtle-bg)', 
            borderRadius: '0.5rem', 
            padding: '1rem', 
            border: '1px solid var(--border-color)',
            fontSize: `${0.875 * fontSize}rem`,
            lineHeight: 1.6,
            color: 'var(--text-color-light)',
            whiteSpace: 'pre-line'
        }}>
            {criteria}
        </div>
    </div>
);

export default UserCriteriaPanel; 