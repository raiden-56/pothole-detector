import { Box, CircularProgress } from '@mui/material';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, Suspense, useEffect } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';

import { api, setAuthFailureHandler } from '@/api/client';
import { loadTokens } from '@/api/tokens';
import type { User } from '@/api/types';
import { loggedOut, useAppDispatch, useAppSelector, userLoaded } from '@/app/store';
import { homeFor, ProtectedRoute } from '@/components/ProtectedRoute';
import { AppLayout } from '@/layouts/AppLayout';

const Landing = lazy(() => import('@/pages/public/Landing'));
const Login = lazy(() => import('@/pages/public/Login'));
const Register = lazy(() => import('@/pages/public/Register'));
const AnonymousReport = lazy(() => import('@/pages/public/AnonymousReport'));
const TrackReport = lazy(() => import('@/pages/public/TrackReport'));
const NotFound = lazy(() => import('@/pages/public/NotFound'));

const CitizenHome = lazy(() => import('@/pages/citizen/CitizenHome'));
const NewReport = lazy(() => import('@/pages/citizen/NewReport'));
const MyReports = lazy(() => import('@/pages/citizen/MyReports'));
const ReportDetailPage = lazy(() => import('@/pages/shared/ReportDetailPage'));
const NearbyMap = lazy(() => import('@/pages/citizen/NearbyMap'));
const LiveCamera = lazy(() => import('@/pages/citizen/LiveCamera'));
const Notifications = lazy(() => import('@/pages/shared/Notifications'));

const AdminDashboard = lazy(() => import('@/pages/admin/AdminDashboard'));
const AdminReports = lazy(() => import('@/pages/admin/AdminReports'));
const AdminMap = lazy(() => import('@/pages/admin/AdminMap'));
const Tasks = lazy(() => import('@/pages/admin/Tasks'));
const TaskDetailPage = lazy(() => import('@/pages/admin/TaskDetail'));
const Teams = lazy(() => import('@/pages/admin/Teams'));
const Insights = lazy(() => import('@/pages/admin/Insights'));

const SuperDashboard = lazy(() => import('@/pages/super/SuperDashboard'));
const Cities = lazy(() => import('@/pages/super/Cities'));
const Departments = lazy(() => import('@/pages/super/Departments'));
const Users = lazy(() => import('@/pages/super/Users'));
const Roles = lazy(() => import('@/pages/super/Roles'));
const Categories = lazy(() => import('@/pages/super/Categories'));
const SystemConfig = lazy(() => import('@/pages/super/SystemConfig'));
const Models = lazy(() => import('@/pages/super/Models'));
const AuditLogs = lazy(() => import('@/pages/super/AuditLogs'));

const Loading = () => (
  <Box sx={{ display: 'grid', placeItems: 'center', minHeight: '50vh' }}>
    <CircularProgress aria-label="Loading" />
  </Box>
);

const ADMIN = ['dept_admin', 'super_admin'] as const;

export default function App() {
  const dispatch = useAppDispatch();
  const qc = useQueryClient();
  const { user, status } = useAppSelector((s) => s.auth);

  useEffect(() => {
    setAuthFailureHandler(() => {
      dispatch(loggedOut());
      qc.clear();
    });
    if (!loadTokens()) {
      dispatch(loggedOut());
      return;
    }
    api.get<User>('/auth/me').then((u) => dispatch(userLoaded(u))).catch(() => dispatch(loggedOut()));
  }, [dispatch, qc]);

  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/" element={status === 'authenticated' ? <Navigate to={homeFor(user?.role)} replace /> : <Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/report" element={<AnonymousReport />} />
        <Route path="/track" element={<TrackReport />} />

        <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
          <Route path="/app" element={<CitizenHome />} />
          <Route path="/app/report/new" element={<NewReport />} />
          <Route path="/app/live" element={<LiveCamera />} />
          <Route path="/app/reports" element={<MyReports />} />
          <Route path="/app/reports/:id" element={<ReportDetailPage />} />
          <Route path="/app/nearby" element={<NearbyMap />} />
          <Route path="/notifications" element={<Notifications />} />

          <Route path="/admin" element={<ProtectedRoute roles={['dept_admin']}><AdminDashboard /></ProtectedRoute>} />
          <Route path="/admin/reports" element={<ProtectedRoute roles={[...ADMIN]}><AdminReports /></ProtectedRoute>} />
          <Route path="/admin/reports/:id" element={<ProtectedRoute roles={[...ADMIN]}><ReportDetailPage /></ProtectedRoute>} />
          <Route path="/admin/map" element={<ProtectedRoute roles={[...ADMIN]}><AdminMap /></ProtectedRoute>} />
          <Route path="/admin/tasks" element={<ProtectedRoute roles={[...ADMIN]}><Tasks /></ProtectedRoute>} />
          <Route path="/admin/tasks/:id" element={<ProtectedRoute roles={[...ADMIN]}><TaskDetailPage /></ProtectedRoute>} />
          <Route path="/admin/teams" element={<ProtectedRoute roles={[...ADMIN]}><Teams /></ProtectedRoute>} />
          <Route path="/admin/insights" element={<ProtectedRoute roles={[...ADMIN]}><Insights /></ProtectedRoute>} />

          <Route path="/super" element={<ProtectedRoute roles={['super_admin']}><SuperDashboard /></ProtectedRoute>} />
          <Route path="/super/cities" element={<ProtectedRoute roles={['super_admin']}><Cities /></ProtectedRoute>} />
          <Route path="/super/departments" element={<ProtectedRoute roles={['super_admin']}><Departments /></ProtectedRoute>} />
          <Route path="/super/users" element={<ProtectedRoute roles={['super_admin']}><Users /></ProtectedRoute>} />
          <Route path="/super/roles" element={<ProtectedRoute roles={['super_admin']}><Roles /></ProtectedRoute>} />
          <Route path="/super/categories" element={<ProtectedRoute roles={['super_admin']}><Categories /></ProtectedRoute>} />
          <Route path="/super/config" element={<ProtectedRoute roles={['super_admin']}><SystemConfig /></ProtectedRoute>} />
          <Route path="/super/models" element={<ProtectedRoute roles={['super_admin']}><Models /></ProtectedRoute>} />
          <Route path="/super/audit" element={<ProtectedRoute roles={['super_admin']}><AuditLogs /></ProtectedRoute>} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
