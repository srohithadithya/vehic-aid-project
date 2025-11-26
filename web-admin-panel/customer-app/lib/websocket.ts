export class ServiceWebSocket {
    private socket: WebSocket | null = null;
    private url: string;
    private onMessage: (data: any) => void;

    constructor(requestId: number, onMessage: (data: any) => void) {
        this.url = `ws://localhost:8000/ws/service/${requestId}/`;
        this.onMessage = onMessage;
    }

    connect() {
        this.socket = new WebSocket(this.url);

        this.socket.onopen = () => {
            console.log('WebSocket connected');
        };

        this.socket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.onMessage(data);
        };

        this.socket.onclose = () => {
            console.log('WebSocket disconnected');
        };

        this.socket.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
    }

    disconnect() {
        if (this.socket) {
            this.socket.close();
            this.socket = null;
        }
    }
}
