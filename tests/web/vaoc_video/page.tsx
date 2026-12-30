import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { useWebRTC } from '@/app/_hooks/webrtc';
const Viewer = () => {
	const { videoRef, connectionState } = useWebRTC('/webcam/webrtc');
	return <><video ref={videoRef} autoPlay muted playsInline /><p id="state">{connectionState}</p></>;
};
const App = () => {
	const [on, set] = useState(true);
	return <><button onClick={() => set(!on)}>toggle</button>{on && <Viewer />}</>;
};
const strict = location.search.includes('strict');
createRoot(document.getElementById('root')!).render(strict ? <React.StrictMode><App /></React.StrictMode> : <App />);
