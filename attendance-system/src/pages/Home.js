import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

function Home() {
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const videoRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const navigate = useNavigate();
  const [status, setStatus] = useState('Waiting for face...');
  const [processing, setProcessing] = useState(false);
  const [isCameraOn, setIsCameraOn] = useState(false);

  // Ref to store the timeout ID for the attendance loop
  const attendanceTimeoutRef = useRef(null);

  // Adjusted useEffect to only call startCamera and include cleanup
  useEffect(() => {
    startCamera();

    // Cleanup function
    return () => {
      stopCamera(); // Stop camera when component unmounts
      // Also clear the attendance loop timeout on unmount
      if (attendanceTimeoutRef.current) {
        clearTimeout(attendanceTimeoutRef.current);
      }
    };
  }, []); // Empty dependency array to run once on mount

  // New useEffect to start/stop attendance loop based on isCameraOn state
  useEffect(() => {
    if (isCameraOn) {
      console.log('useEffect[isCameraOn]: Camera is ON, starting attendance detection loop');
      // Start the polling loop after a short delay to ensure everything is ready
      attendanceTimeoutRef.current = setTimeout(detectFaceAndMarkAttendance, 1000); // Initial delay
    } else {
      console.log('useEffect[isCameraOn]: Camera is OFF, clearing attendance detection loop');
      // Clear the timeout if camera turns off
      if (attendanceTimeoutRef.current) {
        clearTimeout(attendanceTimeoutRef.current);
      }
    }

    // Cleanup for this effect: clear timeout if dependency changes or component unmounts
    return () => {
      if (attendanceTimeoutRef.current) {
        clearTimeout(attendanceTimeoutRef.current);
      }
    };
  }, [isCameraOn]); // Dependency array: run this effect when isCameraOn changes

  const startCamera = async () => {
    if (isCameraOn) return; // Prevent starting if already on
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        mediaStreamRef.current = stream;
        setIsCameraOn(true); // Set state to true on success
        setError(''); // Clear any previous error
        console.log('startCamera: Camera started and isCameraOn set to true');
      }
    } catch (err) {
      console.error('Error accessing camera:', err);
      setError('Failed to access camera. Please ensure camera permissions are granted.');
      setIsCameraOn(false); // Set state to false on error
      console.log('startCamera: Camera failed to start, isCameraOn set to false');
    }
  };

  const stopCamera = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach(track => track.stop());
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
      mediaStreamRef.current = null;
      setIsCameraOn(false);
      console.log('stopCamera: Camera stopped and isCameraOn set to false');
    }
  };

  const handleLoginClick = (role) => {
    navigate(`/login?role=${role}`);
  };

  const detectFaceAndMarkAttendance = async () => {
    console.log(`detectFaceAndMarkAttendance: Check conditions - isCameraOn: ${isCameraOn}, videoRef.current: ${!!videoRef.current}, processing: ${processing}`);
    if (!isCameraOn || !videoRef.current || processing) {
      console.log('detectFaceAndMarkAttendance: Skipping - camera not on, no video ref, or processing');
      setTimeout(detectFaceAndMarkAttendance, 5000);
      return;
    }

    console.log('detectFaceAndMarkAttendance: Conditions met, attempting to process');
    setProcessing(true);
    setError('');
    setSuccess('');

    const canvas = document.createElement('canvas');
    canvas.width = videoRef.current.videoWidth;
    canvas.height = videoRef.current.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    console.log('detectFaceAndMarkAttendance: Image captured to canvas');

    canvas.toBlob(async (blob) => {
      if (!blob) {
        console.error('detectFaceAndMarkAttendance: Failed to create blob');
        setError('Failed to capture image');
        setProcessing(false);
        setTimeout(detectFaceAndMarkAttendance, 5000);
        return;
      }
      console.log('detectFaceAndMarkAttendance: Blob created', blob);

      const formData = new FormData();
      formData.append('image', blob, 'capture.jpg');

      try {
        console.log('detectFaceAndMarkAttendance: Sending request to /mark_attendance_face');
        const response = await fetch('http://localhost:5000/mark_attendance_face', {
          method: 'POST',
          body: formData,
          credentials: 'include'
        });
        console.log('detectFaceAndMarkAttendance: Received response', response);

        const data = await response.json();
        console.log('detectFaceAndMarkAttendance: Received data', data);

        if (response.ok) {
          setSuccess(data.message);
          setStatus(data.message);
          setTimeout(() => setSuccess(''), 3000);
        } else {
          setError(data.error || 'Failed to mark attendance');
          setStatus(data.error || 'Failed to mark attendance');
        }
      } catch (err) {
        console.error('detectFaceAndMarkAttendance: Error sending request or processing response:', err);
        setError('Failed to mark attendance. Please try again.');
        setStatus('Error during attendance check.');
      } finally {
        setProcessing(false);
        // *** Schedule next detection using the ref and timeout ***
        // Only schedule the next one if the camera is still on
        if (isCameraOn && !processing) { // Add a check here too
           attendanceTimeoutRef.current = setTimeout(detectFaceAndMarkAttendance, 5000);
        }
      }
    }, 'image/jpeg', 0.95);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-100 to-purple-200">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-gray-800 mb-4">Face Recognition Based Attendance Management System</h1>
          <p className="text-lg text-gray-600">Position yourself in front of the camera to mark attendance</p>
          </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Camera Feed */}
          <div className="bg-white rounded-lg shadow-lg p-6">
            <div className="relative">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                className="w-full rounded-lg"
              />
              {/* Status Message Below Camera */}
              <div className="mt-4 flex flex-col items-center">
                <span className={`text-center text-base font-medium ${status && status.includes('success') ? 'text-green-700' : status && status.includes('marked') ? 'text-green-700' : status && status.includes('Error') ? 'text-red-700' : status && status.includes('Failed') ? 'text-red-700' : 'text-gray-700'}`}>{status}</span>
                <span className="mt-2 text-sm text-gray-500">Tip: Make sure your face is well-lit, facing the camera, and not obstructed for best results.</span>
              </div>
            </div>
          </div>

          {/* Login Options */}
          <div className="flex flex-col justify-center">
            <div className="bg-white/80 backdrop-blur-md border border-gray-200 rounded-2xl shadow-xl px-8 py-8 max-w-xs mx-auto flex flex-col items-center">
              <h2 className="text-2xl font-bold mb-4 text-gray-900">Login Options</h2>
              <div className="w-12 border-b-2 border-blue-400 mb-6"></div>
              <div className="space-y-4 w-full">
                <button
                  onClick={() => handleLoginClick('user')}
                  className="w-full bg-blue-500 text-white px-6 py-3 rounded-xl hover:bg-blue-600 transition-all text-lg font-semibold shadow-sm"
                >
                  User Login
                </button>
                <button
                  onClick={() => handleLoginClick('admin')}
                  className="w-full bg-purple-600 text-white px-6 py-3 rounded-xl hover:bg-purple-700 transition-all text-lg font-semibold shadow-sm"
                >
                  Admin Login
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Home; 