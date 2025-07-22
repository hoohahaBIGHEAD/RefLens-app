import { useState, useEffect } from 'react';

export const useFontSize = () => {
    const [fontSize, setFontSize] = useState(1.0);

    useEffect(() => {
        const savedFontSize = localStorage.getItem('font-size');
        if (savedFontSize) {
            setFontSize(parseFloat(savedFontSize));
        }
    }, []);

    useEffect(() => {
        document.documentElement.style.setProperty('--font-scale', fontSize.toString());
        document.body.style.fontSize = `${fontSize}rem`;
        localStorage.setItem('font-size', fontSize.toString());
    }, [fontSize]);

    const handleFontSizeIncrease = () => {
        setFontSize(prev => Math.min(prev + 0.1, 1.5)); // Max 150%
    };
    
    const handleFontSizeDecrease = () => {
        setFontSize(prev => Math.max(prev - 0.1, 0.8)); // Min 80%
    };
    
    const handleFontSizeReset = () => {
        setFontSize(1.0); // Default 100%
    };

    return { fontSize, handleFontSizeIncrease, handleFontSizeDecrease, handleFontSizeReset };
}; 