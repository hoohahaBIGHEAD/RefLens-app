import React, { useMemo } from 'react';
import { T } from '../translations';
import { colorMap, validityMap, intentMap } from '../constants';
import { PieChart, CustomPieLegend } from './Charts';

const StatsPanel = ({ stats, onChartClick, onResetFilter, filter, metadata, theme, totalCount, filteredCount, fontSize = 1.0 }) => {
    const summaryText = useMemo(() => Object.keys(filter).length > 0 ? T.statsSummaryFiltered.replace('{count}', `<strong>${filteredCount}</strong>`).replace('{total}', `<strong>${totalCount}</strong>`) : T.statsSummary.replace('{total}', `<strong>${totalCount}</strong>`), [filter, totalCount, filteredCount]);
    const validityTotal = useMemo(() => Object.values(stats.validity).reduce((a, b) => a + b, 0), [stats.validity]);
    const intentTotal = useMemo(() => Object.values(stats.intent).reduce((a, b) => a + b, 0), [stats.intent]);
    const importanceTotal = useMemo(() => Object.values(stats.importance).reduce((a, b) => a + b, 0), [stats.importance]);
    const handleLegendClick = (type, key) => {
        const labelMap = type === 'validity' ? validityMap : type === 'intent' ? intentMap : null;
        onChartClick(type, labelMap ? labelMap[key] : `Level ${key}`, key);
    };

    return (
        <div style={{display: 'flex', flexDirection: 'column', gap: '2rem'}}>
            <div className="card" style={{position: 'sticky', top: '2rem'}}>
                <h2 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem'}}>{T.statsTitle}</h2>
                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem'}}>
                    <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)'}} dangerouslySetInnerHTML={{ __html: summaryText }} />
                    {Object.keys(filter).length > 0 && <button onClick={onResetFilter} className="btn" style={{fontSize: `${0.75 * fontSize}rem`, padding: '0.25rem 0.75rem'}}>{T.resetFilterBtn}</button>}
                </div>
                <div style={{display: 'flex', flexDirection: 'column', gap: '2rem'}}>
                    <div>
                        <h3 style={{fontWeight: 600, marginBottom: '0.5rem', textAlign: 'center', fontSize: `${1.125 * fontSize}rem`}}>{T.validityChartTitle}</h3>
                        <PieChart id="validityChart" data={stats.validity} onChartClick={onChartClick} theme={theme} />
                        <CustomPieLegend data={stats.validity} colors={colorMap.validity} labels={validityMap} total={validityTotal} onLabelClick={(key) => handleLegendClick('validity', key)} />
                    </div>
                    <div>
                        <h3 style={{fontWeight: 600, marginBottom: '0.5rem', textAlign: 'center', fontSize: `${1.125 * fontSize}rem`}}>{T.intentChartTitle}</h3>
                        <PieChart id="intentChart" data={stats.intent} onChartClick={onChartClick} theme={theme} />
                        <CustomPieLegend data={stats.intent} colors={colorMap.intent} labels={intentMap} total={intentTotal} onLabelClick={(key) => handleLegendClick('intent', key)} />
                    </div>
                    <div>
                        <h3 style={{fontWeight: 600, marginBottom: '0.5rem', textAlign: 'center', fontSize: `${1.125 * fontSize}rem`}}>{T.importanceChartTitle}</h3>
                        <PieChart id="importanceChart" data={stats.importance} onChartClick={onChartClick} theme={theme} />
                        <CustomPieLegend data={stats.importance} colors={colorMap.importance} labels={{}} total={importanceTotal} onLabelClick={(key) => handleLegendClick('importance', key)} />
                    </div>
                </div>
            </div>
        </div>
    );
};

export default StatsPanel; 