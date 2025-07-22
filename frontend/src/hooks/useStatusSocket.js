import { useState, useEffect, useRef, useCallback } from 'react';

export const useStatusSocket = (clientId) => {
    const [statusHistory, setStatusHistory] = useState([]);
    const [isConnected, setIsConnected] = useState(false);
    const socketRef = useRef(null);

    const addStatus = useCallback((newStatus) => {
        setStatusHistory(prev => [newStatus, ...prev]);
    }, []);

    useEffect(() => {
        if (!clientId) return;

        const wsUrl = `ws://localhost:8000/api/ws/${clientId}`;
        socketRef.current = new WebSocket(wsUrl);

        socketRef.current.onopen = () => {
            console.log("WebSocket connected");
            setIsConnected(true);
            addStatus({ agent: "System", message: "Connected to the server.", status: "info" });
        };

        socketRef.current.onmessage = (event) => {
            const data = JSON.parse(event.data);
            addStatus(data);
        };

        socketRef.current.onclose = () => {
            console.log("WebSocket disconnected");
            setIsConnected(false);
            if (statusHistory[0]?.status !== 'success') {
                 addStatus({ agent: "System", message: "Disconnected from the server.", status: "error" });
            }
        };

        socketRef.current.onerror = (error) => {
            console.error("WebSocket error:", error);
            addStatus({ agent: "System", message: "A connection error occurred.", status: "error" });
        };

        return () => {
            if (socketRef.current) {
                socketRef.current.close();
            }
        };
    }, [clientId, addStatus]);

    return { statusHistory, isConnected };
}; 