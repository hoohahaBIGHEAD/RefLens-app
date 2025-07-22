import React, { useMemo } from 'react';
import { T } from '../translations';
import { priorityTypes } from '../constants';
import { ReferencePieChart, ReferenceCustomPieLegend } from './Charts';

const ReferenceStatsPanel = ({ stats, onChartClick, onResetFilter, filter, totalCount, filteredCount, theme, sortOrder, setSortOrder, fontSize = 1.0 }) => {
    const summaryText = useMemo(() => {
        if (Object.keys(filter).length > 0) {
            return T.showingCount.replace('{count}', `<strong>${filteredCount}</strong>`).replace('{total}', `<strong>${totalCount}</strong>`);
        }
        return T.totalCount.replace('{total}', `<strong>${totalCount}</strong>`);
    }, [filter, totalCount, filteredCount]);

    const handleLegendClick = (type, score) => onChartClick(type, score);

    return (
        <div style={{display: 'flex', flexDirection: 'column', gap: '2rem'}}>
            <div className="card" style={{position: 'sticky', top: '2rem'}}>
                <h2 style={{fontSize: `${1.25 * fontSize}rem`, fontWeight: 'bold', marginBottom: '1rem'}}>{T.statsTitle}</h2>
                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem'}}>
                    <p style={{fontSize: `${0.875 * fontSize}rem`, color: 'var(--text-color-light)'}} dangerouslySetInnerHTML={{ __html: summaryText }} />
                    {Object.keys(filter).length > 0 && <button onClick={onResetFilter} className="btn" style={{fontSize: `${0.75 * fontSize}rem`, padding: '0.25rem 0.75rem'}}>{T.resetFilterBtn}</button>}
                </div>
                <div style={{display: 'flex', flexDirection: 'column', gap: '2rem'}}>
                    {Object.entries(priorityTypes).map(([typeKey, typeValue]) => (
                        <div key={typeKey}>
                            <h3 style={{fontWeight: 600, marginBottom: '0.5rem', textAlign: 'center', color: typeValue.color, fontSize: `${1.125 * fontSize}rem`}}>{typeValue.label}</h3>
                            <ReferencePieChart id={typeKey} data={stats[typeKey]} onChartClick={onChartClick} theme={theme} />
                            <ReferenceCustomPieLegend data={stats[typeKey]} onLabelClick={(score) => handleLegendClick(typeKey, score)} />
                        </div>
                    ))}
                </div>
                
                {/* 정렬 옵션 */}
                <div style={{marginTop: '2rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)'}}>
                    <div style={{display: 'flex', alignItems: 'center', gap: '1rem'}}>
                        <span style={{fontSize: `${0.875 * fontSize}rem`, fontWeight: 600}}>{T.sortBy}</span>
                        <div style={{display: 'flex', borderRadius: '0.375rem', boxShadow: 'var(--shadow-sm)'}}>
                            <button onClick={() => setSortOrder('desc')} style={{padding: '0.5rem 1rem', fontSize: `${0.875 * fontSize}rem`, border: '1px solid var(--border-color)', backgroundColor: sortOrder === 'desc' ? 'var(--accent-color)' : 'var(--card-bg-color)', color: sortOrder === 'desc' ? 'white' : 'var(--text-color)', borderRadius: '0.375rem 0 0 0.375rem', cursor: 'pointer'}}>{T.sortDesc}</button>
                            <button onClick={() => setSortOrder('asc')} style={{padding: '0.5rem 1rem', fontSize: `${0.875 * fontSize}rem`, border: '1px solid var(--border-color)', borderLeft: 'none', backgroundColor: sortOrder === 'asc' ? 'var(--accent-color)' : 'var(--card-bg-color)', color: sortOrder === 'asc' ? 'white' : 'var(--text-color)', borderRadius: '0 0.375rem 0.375rem 0', cursor: 'pointer'}}>{T.sortAsc}</button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default ReferenceStatsPanel; 