import React from 'react';

const getStatusColor = (status) => {
    switch (status) {
        case 'in_progress':
            return 'text-blue-500';
        case 'success':
            return 'text-green-500';
        case 'error':
            return 'text-red-500';
        case 'info':
        default:
            return 'text-gray-500';
    }
};

const StatusDisplay = ({ statusHistory }) => {
    return (
        <div style={{ maxHeight: '300px', overflowY: 'auto' }}>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 'bold', marginBottom: '1rem', position: 'sticky', top: 0, backgroundColor: 'var(--card-bg-color)', paddingBottom: '0.5rem', zIndex: 1 }}>
                📊 Real-time Analysis Status
            </h2>
            <div>
                {statusHistory.length === 0 ? (
                    <p style={{ color: 'var(--text-color-light)', textAlign: 'center', fontStyle: 'italic' }}>
                        When analysis begins, real-time status will be displayed here.
                    </p>
                ) : (
                    statusHistory.map((status, index) => (
                        <div key={index} style={{ marginBottom: '0.75rem', paddingBottom: '0.75rem', borderBottom: '1px solid var(--border-color)' }}>
                            <p className={`font-semibold ${getStatusColor(status.status)}`}>
                                [{status.agent}]
                            </p>
                            <p style={{ color: 'var(--text-color-light)', fontSize: '0.875rem' }}>{status.message}</p>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

export default StatusDisplay; 