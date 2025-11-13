import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';

export default function UserDashboard() {
  const [attendance, setAttendance] = useState([]);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [filterDate, setFilterDate] = useState('');
  const [filterApplied, setFilterApplied] = useState(false);
  const [isCameraOn, setIsCameraOn] = useState(false);
  const [isFaceRegistered, setIsFaceRegistered] = useState(false);
  const [statusFilter, setStatusFilter] = useState('all');
  const [dateFilter, setDateFilter] = useState('');
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    fetchAttendance();
    checkFaceRegistration();
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  const checkFaceRegistration = async () => {
    try {
      const response = await fetch('http://localhost:5000/check_face_registration', {
        credentials: 'include'
      });
      const data = await response.json();
      setIsFaceRegistered(data.is_registered);
    } catch (err) {
      setError('Failed to check face registration status');
    }
  };

  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ 
        video: { 
          width: { ideal: 640 },
          height: { ideal: 480 }
        } 
      });
      if (videoRef.current) {
      videoRef.current.srcObject = stream;
      streamRef.current = stream;
      setIsCameraOn(true);
        setError(null);
      }
    } catch (err) {
      setError('Failed to access camera');
    }
  };

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(track => track.stop());
      if (videoRef.current) {
      videoRef.current.srcObject = null;
      }
      streamRef.current = null;
      setIsCameraOn(false);
    }
  };

  const registerFace = async () => {
    if (!isCameraOn || !videoRef.current) {
      setError('Please start the camera first');
      return;
    }
    setError('');
    setSuccess('');
      const canvas = document.createElement('canvas');
      canvas.width = videoRef.current.videoWidth;
      canvas.height = videoRef.current.videoHeight;
      const ctx = canvas.getContext('2d');
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(async (blob) => {
      if (!blob) {
        setError('Failed to capture image');
        return;
      }
      const formData = new FormData();
      formData.append('image', blob, 'capture.jpg');
      try {
      const response = await fetch('http://localhost:5000/register_face', {
        method: 'POST',
        body: formData,
        credentials: 'include'
      });
      const data = await response.json();
      if (response.ok) {
        setSuccess('Face registered successfully');
        setIsFaceRegistered(true);
          stopCamera();
      } else {
        setError(data.error || 'Failed to register face');
      }
    } catch (err) {
      setError('Failed to register face');
    }
    }, 'image/jpeg', 0.95);
  };

  const fetchAttendance = async () => {
    try {
      const response = await fetch('http://localhost:5000/get_attendance', {
        credentials: 'include'
      });
      const data = await response.json();
      if (response.ok) {
        setAttendance(data.attendance);
      }
    } catch (err) {
      setError('Failed to fetch attendance records');
    }
  };

  const handleLogout = async () => {
    try {
      await fetch('http://localhost:5000/logout', { method: 'GET', credentials: 'include' });
      navigate('/');
    } catch (err) {
      setError('Logout failed');
    }
  };

  const handleClearFilter = () => {
    setDateFilter('');
    setStatusFilter('all');
  };

  const handleApplyFilter = () => {
    setFilterApplied(true);
  };

  // Filter attendance based on date and status
  const filteredAttendance = attendance.filter(record => {
    const dateMatch = dateFilter ? record.date === dateFilter : true;
    const statusMatch = statusFilter !== 'all' ? record.status === statusFilter : true;
    return dateMatch && statusMatch;
  });

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-100 to-purple-200">
      <div className="container mx-auto px-4 py-8">
        <div className="flex justify-between items-center mb-8">
          <h1 className="text-2xl font-bold">User Dashboard</h1>
          <button
            onClick={handleLogout}
            className="bg-red-500 text-white px-4 py-2 rounded hover:bg-red-600 transition-colors"
          >
            Logout
          </button>
        </div>

        {/* Status Messages - Single Section for All Messages */}
        <div className="mb-4">
          {error && (
            <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-2">
              {error}
            </div>
          )}
          {success && (
            <div className="bg-green-100 border border-green-400 text-green-700 px-4 py-3 rounded">
              {success}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {/* Face Registration Section - Always on the right */}
          <div className="md:col-span-1 order-first md:order-last">
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-xl font-semibold mb-4">Face Registration</h2>
                {isFaceRegistered ? (
                     <div className="text-center p-4 bg-green-50 rounded-lg">
                         <p className="text-green-700 font-semibold mb-2">Your face is registered!</p>
                            <button
                                onClick={() => {
                                setIsFaceRegistered(false);
                                startCamera();
                                }}
                                className="bg-blue-500 text-white px-4 py-2 rounded hover:bg-blue-600 transition-colors disabled:opacity-50"
                            >
                                Re-register Face
                            </button>
                    </div>
                 ) : (
                <>
                <div className="mb-4">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                className="w-full rounded-lg"
              />
                </div>
                <div className="flex gap-4">
                <button
                  onClick={startCamera}
                    disabled={isCameraOn}
                    className="bg-blue-500 text-white px-4 py-2 rounded hover:bg-blue-600 transition-colors disabled:opacity-50"
                >
                  Start Camera
                </button>
                  <button
                    onClick={stopCamera}
                    disabled={!isCameraOn}
                    className="bg-gray-500 text-white px-4 py-2 rounded hover:bg-gray-600 transition-colors disabled:opacity-50"
                  >
                    Stop Camera
                  </button>
                </div>
                    <button
                      onClick={registerFace}
                  disabled={!isCameraOn}
                  className="mt-4 w-full bg-purple-500 text-white px-4 py-2 rounded hover:bg-purple-600 transition-colors disabled:opacity-50"
                    >
                      Register Face
                    </button>
                </>
              )}
          </div>
        </div>

        {/* Attendance Records Section */}
          <div className={isFaceRegistered ? "md:col-span-2" : "md:col-span-2"}>
        <div className="bg-white rounded-lg shadow-md p-6">
              <div className="flex justify-between items-center mb-4">
                <h2 className="text-xl font-semibold">Attendance Records</h2>
                <div className="flex gap-4">
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="border rounded px-3 py-2"
                  >
                    <option value="all">All Status</option>
                    <option value="present">Present</option>
                    <option value="absent">Absent</option>
                  </select>
                  <input
                    type="date"
                    value={dateFilter}
                    onChange={(e) => setDateFilter(e.target.value)}
                    className="border rounded px-3 py-2"
                  />
                  <button
                    onClick={handleApplyFilter}
                    className="bg-blue-500 text-white px-4 py-2 rounded hover:bg-blue-600 transition-colors"
                  >
                    Apply Filter
                  </button>
                  <button
                    onClick={handleClearFilter}
                    className="bg-gray-500 text-white px-4 py-2 rounded hover:bg-gray-600 transition-colors"
                  >
                    Clear Filter
                  </button>
                </div>
              </div>

          <div className="overflow-x-auto">
                <table className="min-w-full">
                  <thead>
                    <tr>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Date
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Time In
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Time Out
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Status
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Duration
                      </th>
                </tr>
              </thead>
                  <tbody className="bg-white">
                    {filteredAttendance.map((record) => (
                      <tr key={record.id} className="border-b border-gray-200">
                        <td className="px-6 py-4 whitespace-nowrap">
                          {record.date}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {record.in_time}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {record.out_time || '-'}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${
                            record.status === 'present'
                              ? 'bg-green-100 text-green-800'
                              : 'bg-red-100 text-red-800'
                          }`}>
                            {record.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {record.duration || '-'}
                        </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
          </div>
          </div>
      </div>
    </div>
  );
} 