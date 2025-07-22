import React, { useEffect, useRef } from 'react';
import { Chart, registerables } from 'chart.js';
import ChartDataLabels from 'chartjs-plugin-datalabels';
import { colorMap, validityMap, intentMap, scoreColors } from '../constants';
import { T } from '../translations';

Chart.register(...registerables, ChartDataLabels);

export const PieChart = ({ id, data, onChartClick, theme }) => {
    const chartRef = useRef(null);
    const chartInstanceRef = useRef(null);

    useEffect(() => {
        if (chartInstanceRef.current) chartInstanceRef.current.destroy();
        if (chartRef.current && data) {
            const ctx = chartRef.current.getContext('2d');
            const total = Object.values(data).reduce((acc, val) => acc + val, 0);
            if (total === 0) { ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height); return; }

            const labels = Object.keys(data);
            const chartData = Object.values(data);
            const colorScheme = id === 'validityChart' ? colorMap.validity : id === 'intentChart' ? colorMap.intent : colorMap.importance;

            chartInstanceRef.current = new Chart(ctx, {
                type: 'pie',
                data: {
                    labels: labels,
                    datasets: [{ data: chartData, backgroundColor: labels.map(l => colorScheme[l]), borderColor: theme === 'dark' ? '#1e293b' : '#ffffff', borderWidth: 3 }]
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    onClick: (e, elements) => {
                        if (elements.length > 0) {
                            const labelKey = chartInstanceRef.current.data.labels[elements[0].index];
                            const type = id.replace('Chart', '');
                            const labelMap = type === 'validity' ? validityMap : type === 'intent' ? intentMap : null;
                            const finalLabel = labelMap ? labelMap[labelKey] : `Level ${labelKey}`;
                            onChartClick(type, finalLabel, labelKey);
                        }
                    },
                    plugins: {
                        legend: { display: false }, title: { display: false },
                        datalabels: {
                            formatter: (val, context) => {
                                const percentage = (val / total * 100);
                                return percentage > 5 ? percentage.toFixed(1) + '%' : '';
                            },
                            color: '#ffffff', font: { weight: 'bold', size: 12 }, textStrokeColor: 'rgba(0,0,0,0.4)', textStrokeWidth: 2,
                        }
                    }
                }
            });
        }
        return () => { if (chartInstanceRef.current) chartInstanceRef.current.destroy(); };
    }, [data, id, onChartClick, theme]);

    return <div style={{height: '15rem'}}><canvas ref={chartRef}></canvas></div>;
};

export const CustomPieLegend = ({ data, colors, labels, total, onLabelClick }) => {
    if (total === 0) return <div className="text-center text-sm text-[--text-color-light]" style={{marginTop: '1rem'}}>No data to display for this filter.</div>;
    return (
        <ul style={{marginTop: '1rem', listStyle: 'none', padding: 0, gap: '0.5rem'}}>
            {Object.entries(data).sort(([, a], [, b]) => b - a).map(([key, count]) => (
                <li key={key} onClick={() => onLabelClick(key)} style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', cursor: 'pointer', padding: '0.25rem', borderRadius: '0.375rem'}} className="hover:bg-[--subtle-bg-hover]">
                    <div style={{display: 'flex', alignItems: 'center'}}>
                        <span style={{ display: 'inline-block', width: '0.75rem', height: '0.75rem', borderRadius: '9999px', marginRight: '0.5rem', flexShrink: 0, backgroundColor: colors[key] }}></span>
                        <span>{labels[key] || `Level ${key}`}</span>
                    </div>
                    <span style={{fontWeight: 600, color: 'var(--text-color-light)', paddingLeft: '0.5rem'}}>
                        {((count / total) * 100).toFixed(1)}% ({count})
                    </span>
                </li>
            ))}
        </ul>
    );
};

export const ReferencePieChart = ({ id, data, onChartClick, theme }) => {
    const chartRef = useRef(null);
    const chartInstanceRef = useRef(null);

    useEffect(() => {
        if (chartInstanceRef.current) chartInstanceRef.current.destroy();
        if (chartRef.current && data) {
            const ctx = chartRef.current.getContext('2d');
            const total = Object.values(data).reduce((acc, val) => acc + val, 0);
            if (total === 0) {
                ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
                return;
            }

            const labels = Object.keys(data);
            const chartData = Object.values(data);

            chartInstanceRef.current = new Chart(ctx, {
                type: 'pie',
                data: {
                    labels: labels,
                    datasets: [{
                        data: chartData,
                        backgroundColor: labels.map(l => scoreColors[l] || '#9ca3af'),
                        borderColor: theme === 'dark' ? '#1e293b' : '#ffffff',
                        borderWidth: 3
                    }]
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    onClick: (e, elements) => {
                        if (elements.length > 0) {
                            const labelKey = chartInstanceRef.current.data.labels[elements[0].index];
                            const type = id.replace('Chart', '');
                            onChartClick(type, labelKey);
                        }
                    },
                    plugins: {
                        legend: { display: false }, title: { display: false },
                        datalabels: {
                            formatter: (val) => Math.round(val),
                            color: '#1f2937',
                            font: { weight: 'bold', size: 14 },
                        }
                    }
                }
            });
        }
        return () => {
            if (chartInstanceRef.current) chartInstanceRef.current.destroy();
        };
    }, [data, id, onChartClick, theme]);

    return <div style={{height: '12rem'}}><canvas ref={chartRef}></canvas></div>;
};

export const ReferenceCustomPieLegend = ({ data, onLabelClick }) => {
    const total = Object.values(data).reduce((a, b) => a + b, 0);
    if (total === 0) return <div style={{textAlign: 'center', fontSize: '0.875rem', color: 'var(--text-color-light)', marginTop: '1rem'}}>No data to display.</div>;
    return (
        <ul style={{marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.875rem', listStyle: 'none', padding: 0}}>
            {Object.entries(data).sort(([keyA], [keyB]) => keyA - keyB).map(([key, count]) => (
                <li key={key} onClick={() => onLabelClick(key)} style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', cursor: 'pointer', padding: '0.25rem', borderRadius: '0.375rem'}} className="hover:bg-[--subtle-bg-hover]">
                    <div style={{display: 'flex', alignItems: 'center'}}>
                        <span style={{display: 'inline-block', width: '0.75rem', height: '0.75rem', borderRadius: '9999px', marginRight: '0.5rem', flexShrink: 0, backgroundColor: scoreColors[key]}}></span>
                        <span>{T.score} {key}</span>
                    </div>
                    <span style={{fontWeight: 600, color: 'var(--text-color-light)', paddingLeft: '0.5rem'}}>
                        {((count / total) * 100).toFixed(0)}% ({count})
                    </span>
                </li>
            ))}
        </ul>
    );
}; 