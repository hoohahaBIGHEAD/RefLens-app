import React from 'react';
import { T } from '../translations';

const ServiceIntro = ({ fontSize = 1.0 }) => (
    <div className="card" style={{ 
        marginTop: '2rem', 
        textAlign: 'center',
        padding: '2rem',
        width: '100%'
    }}>
        <h2 style={{ fontSize: `${1.5 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem' }}>{T.aboutServiceTitle}</h2>
        <p style={{ color: 'var(--text-color-light)', maxWidth: '800px', margin: '0 auto', fontSize: `${1 * fontSize}rem` }}>
            {T.aboutServiceDesc}
        </p>
    </div>
);

export default ServiceIntro; 