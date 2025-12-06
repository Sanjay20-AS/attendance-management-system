import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Camera() {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [status, setStatus] = useState('');
  const [statusType, setStatusType] = useState('info');
  const [isAutoAttendanceEnabled, setIsAutoAttendanceEnabled] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    startCamera();
    return () => {
      if (stream) {
        stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  useEffect(() => {
    if (isAutoAttendanceEnabled && stream) {
      const interval = setInterval(processAttendance, 2000);
      return () => clearInterval(interval);
    }
  }, [isAutoAttendanceEnabled, stream]);

  const startCamera = async () => {
    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({ 
        video: { width: 640, height: 480 } 
      });
      setStream(mediaStream);
      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
      }
    } catch (err) {
      setStatus('Error accessing camera: ' + err.message);
      setStatusType('error');
    }
  };

  const captureImage = async () => {
    if (!videoRef.current || !canvasRef.current) return null;
    
    const video = videoRef.current;
    const canvas = canvasRef.current;
    const context = canvas.getContext('2d');
    
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    
    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve(blob);
      }, 'image/jpeg', 0.95);
    });
  };

  const processAttendance = async () => {
    if (isProcessing) return;
    
    try {
      setIsProcessing(true);
      
      const imageBlob = await captureImage();
      if (!imageBlob) {
        throw new Error('Failed to capture image');
      }

      const formData = new FormData();
      formData.append('image', imageBlob);

      const response = await fetch('http://localhost:5000/mark_attendance', {
        method: 'POST',
        body: formData
      });

      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.error || 'Failed to mark attendance');
      }

      setStatus(data.message);
      setStatusType('success');
    } catch (err) {
      setStatus(err.message);
      setStatusType('error');
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-4">
      <div className="relative">
        <video
          ref={videoRef}
          autoPlay
          playsInline
          className="w-full rounded-lg shadow-lg"
        />
        <canvas ref={canvasRef} className="hidden" />
      </div>

      <div className="mt-4 flex justify-center space-x-4">
        <button
          onClick={() => navigate('/login')}
          className="px-4 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700"
        >
          Login
        </button>
      </div>

      {status && (
        <div className={`mt-4 p-4 rounded-md ${
          statusType === 'error' ? 'bg-red-100 text-red-700' :
          statusType === 'success' ? 'bg-green-100 text-green-700' :
          'bg-blue-100 text-blue-700'
        }`}>
          {status}
        </div>
      )}
    </div>
  );
} 