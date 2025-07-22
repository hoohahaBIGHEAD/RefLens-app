import React from 'react';
import { IconButton } from './common';

const StickyControls = ({ onThemeToggle, onSettingsClick, isReportLoaded, onReturnToUpload, theme, onFontSizeIncrease, onFontSizeDecrease, onFontSizeReset, fontSize }) => (
    <div style={{position: 'fixed', top: '1rem', right: '1rem', zIndex: 50, display: 'flex', flexDirection: 'column', gap: '0.5rem', alignItems: 'flex-end'}}>
        {isReportLoaded && (
             <button onClick={onReturnToUpload} className="btn" style={{
                 padding: '0.5rem 1rem',
                 fontSize: '0.875rem',
                 boxShadow: 'var(--shadow-md)',
                 display: 'flex',
                 alignItems: 'center',
                 gap: '0.5rem'
             }}>
                <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1rem', height: '1rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 13h6m-3-3v6m-9 1V7a2 2 0 012-2h6l2 2h6a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z" />
                </svg>
                New Analysis
            </button>
        )}
        <div style={{display: 'flex', gap: '0.5rem', backgroundColor: 'var(--card-bg-color)', padding: '0.5rem', borderRadius: '0.75rem', boxShadow: 'var(--shadow-md)'}}>
            {/* 폰트 크기 조절 버튼들 */}
            <div style={{display: 'flex', borderRight: '1px solid var(--border-color)', paddingRight: '0.5rem'}}>
                <IconButton onClick={onFontSizeIncrease} title={`Increase font size (Current: ${Math.round(fontSize * 100)}%)`}>
                    <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1rem', height: '1rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 6v6m0 0v6m0-6h6m-6 0H6" /></svg>
                    <span style={{fontSize: '0.6rem', fontWeight: 'bold'}}>A</span>
                </IconButton>
                <IconButton onClick={onFontSizeDecrease} title={`Decrease font size (Current: ${Math.round(fontSize * 100)}%)`}>
                    <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1rem', height: '1rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M18 12H6" /></svg>
                    <span style={{fontSize: '0.6rem', fontWeight: 'bold'}}>A</span>
                </IconButton>
                <IconButton onClick={onFontSizeReset} title="Reset font size (100%)">
                    <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1rem', height: '1rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
                </IconButton>
            </div>
            
            {/* 기존 버튼들 */}
            <div style={{display: 'flex'}}>
                <IconButton onClick={onThemeToggle}>
                    {theme === 'dark' ? 
                        <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1.25rem', height: '1.25rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"></path></svg> :
                        <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1.25rem', height: '1.25rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"></path></svg>
                    }
                </IconButton>
                {isReportLoaded && (
                    <IconButton onClick={onSettingsClick}>
                        <svg xmlns="http://www.w3.org/2000/svg" style={{width: '1.25rem', height: '1.25rem'}} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.11 2.37-2.37.996.608 2.296.096 2.572-1.065z"></path><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path></svg>
                    </IconButton>
                )}
            </div>
        </div>
    </div>
);

export default StickyControls; 