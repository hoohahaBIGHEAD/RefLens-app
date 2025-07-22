import React from 'react';

const Header = ({ title, subtitle, fontSize = 1.0 }) => (
    <header style={{marginBottom: '2rem', textAlign: 'center', position: 'relative'}}>
        <h1 style={{fontSize: `${2.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '0.5rem'}}>{title}</h1>
        {subtitle && <p style={{fontSize: `${1.125 * fontSize}rem`, color: 'var(--text-color-light)'}}>{subtitle}</p>}
    </header>
);

export default Header; 