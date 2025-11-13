import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

const AdminDashboard = () => {
  const [activeTab, setActiveTab] = useState('attendance');
  const [attendance, setAttendance] = useState([]);
  const [users, setUsers] = useState([]);
  const [filters, setFilters] = useState({ date: '', name: '', register_number: '', status: '' });
  const [newUser, setNewUser] = useState({ username: '', password: '', role: 'user', register_number: '' });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const navigate = useNavigate();

  useEffect(() => {
    fetchAttendance();
    fetchUsers();
  }, []);

  const fetchAttendance = async () => {
    try {
      const response = await fetch('http://localhost:5000/get_attendance', { credentials: 'include' });
      const data = await response.json();
      if (response.ok) {
        setAttendance(data.attendance);
      } else {
        setError(data.error || 'Failed to fetch attendance records');
      }
    } catch (err) {
      setError('Failed to fetch attendance records');
    }
  };

  const fetchUsers = async () => {
    try {
      const response = await fetch('http://localhost:5000/get_users', { credentials: 'include' });
      const data = await response.json();
      if (response.ok) {
        setUsers(data.users.filter(u => u.role === 'user'));
      } else {
        setError(data.error || 'Failed to fetch users');
      }
    } catch (err) {
      setError('Failed to fetch users');
    }
  };

  const handleFilterChange = (e) => {
    setFilters({ ...filters, [e.target.name]: e.target.value });
  };

  const applyFilters = () => {
    fetchAttendance();
  };

  const clearFilters = () => {
    setFilters({ date: '', name: '', register_number: '', status: '' });
    fetchAttendance();
  };

  const filteredAttendance = attendance.filter((record) => {
    return (
      (!filters.date || record.date === filters.date) &&
      (!filters.name || record.username.toLowerCase().includes(filters.name.toLowerCase())) &&
      (!filters.register_number || record.register_number.toLowerCase().includes(filters.register_number.toLowerCase())) &&
      (!filters.status || record.status === filters.status)
    );
  });

  const handleUserInputChange = (e) => {
    setNewUser({ ...newUser, [e.target.name]: e.target.value });
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const response = await fetch('http://localhost:5000/register_user', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(newUser),
      });
      const data = await response.json();
      if (response.ok) {
        setSuccess('User created successfully');
        setNewUser({ username: '', password: '', role: 'user', register_number: '' });
        fetchUsers();
      } else {
        setError(data.error || 'Failed to create user');
      }
    } catch (err) {
      setError('Failed to create user');
    }
  };

  const handleLogout = async () => {
    try {
      await fetch('http://localhost:5000/logout', { method: 'GET', credentials: 'include' });
      navigate('/');
    } catch (err) {
      setError('Failed to logout');
    }
  };

  const handleDeleteUser = async (userId) => {
    setError('');
      try {
      const response = await fetch(`http://localhost:5000/delete_user/${userId}`, {
          method: 'DELETE',
        credentials: 'include',
        });
      const data = await response.json();
        if (response.ok) {
          setSuccess('User deleted successfully');
          fetchUsers();
        } else {
        setError(data.error || 'Failed to delete user');
        }
      } catch (err) {
        setError('Failed to delete user');
    }
  };

  // Helper function to format date to 12-hour format
  function formatTo12Hour(datetimeStr) {
    if (!datetimeStr) return '-';
    // Parse as UTC and display in local time
    const [datePart, timePart] = datetimeStr.split(' ');
    const [year, month, day] = datePart.split('-');
    const [hour, minute, second] = timePart.split(':');
    // Create a Date object in UTC
    const utcDate = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
    // Format in local 12-hour format
    return utcDate.toLocaleString('en-US', {
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true
    });
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-100 to-purple-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex justify-between items-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Admin Dashboard</h1>
          <button
            onClick={handleLogout}
            className="bg-red-500 text-white px-4 py-2 rounded hover:bg-red-600 transition-colors"
          >
            Logout
          </button>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex items-center justify-between mb-6">
            <div className="flex space-x-4">
              <button
                onClick={() => setActiveTab('attendance')}
                className={`px-4 py-2 rounded-md ${
                  activeTab === 'attendance'
                    ? 'bg-blue-500 text-white'
                    : 'bg-gray-100 text-gray-700'
                }`}
              >
                Attendance
              </button>
              <button
                onClick={() => setActiveTab('users')}
                className={`px-4 py-2 rounded-md ${
                  activeTab === 'users'
                    ? 'bg-blue-500 text-white'
                    : 'bg-gray-100 text-gray-700'
                }`}
              >
                Users
              </button>
            </div>
            {activeTab === 'attendance' && (
              <div className="flex space-x-4">
                <button
                  onClick={clearFilters}
                  className="bg-gray-500 text-white px-4 py-2 rounded hover:bg-gray-600 transition-colors"
                >
                  Clear Filters
                </button>
                <button
                  onClick={applyFilters}
                  className="bg-blue-500 text-white px-4 py-2 rounded hover:bg-blue-600 transition-colors"
                >
                  Apply Filters
                </button>
              </div>
            )}
          </div>

          {activeTab === 'attendance' && (
            <div className="space-y-6">
              <h2 className="text-2xl font-semibold mb-4">Attendance Management</h2>
              <div className="flex flex-wrap gap-4 mb-4">
                <input
                  type="date"
                  name="date"
                  value={filters.date}
                  onChange={handleFilterChange}
                  className="border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm px-3 py-2 text-gray-900 bg-white"
                  placeholder="Date"
                />
                <input
                  type="text"
                  name="name"
                  value={filters.name}
                  onChange={handleFilterChange}
                  className="border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm px-3 py-2 text-gray-900 bg-white"
                  placeholder="Name"
                />
                <input
                  type="text"
                  name="register_number"
                  value={filters.register_number}
                  onChange={handleFilterChange}
                  className="border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm px-3 py-2 text-gray-900 bg-white"
                  placeholder="Register Number"
                />
                <select
                  name="status"
                  value={filters.status}
                  onChange={handleFilterChange}
                  className="border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm px-3 py-2 text-gray-900 bg-white"
                >
                  <option value="">All Status</option>
                  <option value="present">Present</option>
                  <option value="absent">Absent</option>
                </select>
                <button onClick={applyFilters} className="bg-blue-500 text-white px-4 py-2 rounded">Apply Filter</button>
                <button onClick={clearFilters} className="bg-gray-300 text-gray-700 px-4 py-2 rounded">Clear Filter</button>
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-full">
                  <thead>
                    <tr>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Date
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Username
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Register Number
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Status
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Time In
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Time Out
                      </th>
                      <th className="px-6 py-3 border-b-2 border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Duration
                      </th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-gray-200">
                    {filteredAttendance.map((record) => (
                      <tr key={record.id} className="border-b border-gray-200">
                        <td className="px-6 py-4 whitespace-nowrap">{record.date}</td>
                        <td className="px-6 py-4 whitespace-nowrap">{record.username}</td>
                        <td className="px-6 py-4 whitespace-nowrap">{record.register_number}</td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${
                            record.status === 'present'
                              ? 'bg-green-100 text-green-800'
                              : 'bg-red-100 text-red-800'
                          }`}>
                            {record.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">{record.in_time || '-'}</td>
                        <td className="px-6 py-4 whitespace-nowrap">{record.out_time || '-'}</td>
                        <td className="px-6 py-4 whitespace-nowrap">{record.duration || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'users' && (
        <div className="bg-white rounded-lg shadow-md p-6 mb-8">
              <h2 className="text-2xl font-semibold mb-4">User Management</h2>
              {/* Create New User Form */}
              <div className="mb-8 p-6 bg-gray-50 rounded-lg">
                <h3 className="text-xl font-semibold mb-4">Create New User</h3>
                <form onSubmit={handleCreateUser} className="grid grid-cols-1 md:grid-cols-2 gap-4 lg:grid-cols-4 items-end">
            <div>
                    <label htmlFor="username" className="block text-sm font-medium text-gray-700">Username</label>
              <input
                type="text"
                      id="username"
                      name="username"
                value={newUser.username}
                      onChange={handleUserInputChange}
                      className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm text-gray-900 bg-white"
                required
              />
            </div>
            <div>
                    <label htmlFor="password" className="block text-sm font-medium text-gray-700">Password</label>
              <input
                type="password"
                      id="password"
                      name="password"
                value={newUser.password}
                      onChange={handleUserInputChange}
                      className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm text-gray-900 bg-white"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="register_number" className="block text-sm font-medium text-gray-700">Register Number</label>
                    <input
                      type="text"
                      id="register_number"
                      name="register_number"
                      value={newUser.register_number}
                      onChange={handleUserInputChange}
                      className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm text-gray-900 bg-white"
                required
              />
            </div>
            <div>
                    <label htmlFor="role" className="block text-sm font-medium text-gray-700">Role</label>
              <select
                      id="role"
                      name="role"
                value={newUser.role}
                      onChange={handleUserInputChange}
                      className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm text-gray-900 bg-white"
              >
                <option value="user">User</option>
                <option value="admin">Admin</option>
              </select>
            </div>
                  <div className="md:col-span-2 lg:col-span-4 flex justify-end">
            <button
              type="submit"
              className="bg-blue-500 text-white px-4 py-2 rounded-md hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
            >
              Create User
            </button>
                  </div>
          </form>
                {/* Status Messages for User Creation/Deletion */}
                {error && (
                  <div className="mt-4 p-4 bg-red-100 text-red-700 rounded-md">{error}</div>
                )}
                {success && (
                  <div className="mt-4 p-4 bg-green-100 text-green-700 rounded-md">{success}</div>
                )}
        </div>

              {/* User List Table */}
              <div>
                <h3 className="text-xl font-semibold mb-4">Existing Users</h3>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Username</th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Role</th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Register Number</th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Created At</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {users.map((user) => (
                  <tr key={user.id}>
                          <td className="px-6 py-4 whitespace-nowrap">{user.username}</td>
                          <td className="px-6 py-4 whitespace-nowrap">{user.role}</td>
                          <td className="px-6 py-4 whitespace-nowrap">{user.register_number}</td>
                          <td className="px-6 py-4 whitespace-nowrap">{formatTo12Hour(user.registered_at)}</td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <button
                        onClick={() => handleDeleteUser(user.id)}
                              className="text-red-600 hover:text-red-900 text-sm font-medium"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
          </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AdminDashboard;