import AddAPhotoOutlinedIcon from '@mui/icons-material/AddAPhotoOutlined';
import AdminPanelSettingsOutlinedIcon from '@mui/icons-material/AdminPanelSettingsOutlined';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import DarkModeOutlinedIcon from '@mui/icons-material/DarkModeOutlined';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import EngineeringOutlinedIcon from '@mui/icons-material/EngineeringOutlined';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined';
import LightModeOutlinedIcon from '@mui/icons-material/LightModeOutlined';
import ListAltOutlinedIcon from '@mui/icons-material/ListAltOutlined';
import LocationCityOutlinedIcon from '@mui/icons-material/LocationCityOutlined';
import LogoutOutlinedIcon from '@mui/icons-material/LogoutOutlined';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import MemoryOutlinedIcon from '@mui/icons-material/MemoryOutlined';
import MenuIcon from '@mui/icons-material/Menu';
import NotificationsOutlinedIcon from '@mui/icons-material/NotificationsOutlined';
import PeopleOutlineIcon from '@mui/icons-material/PeopleOutline';
import TuneOutlinedIcon from '@mui/icons-material/TuneOutlined';
import VideocamOutlinedIcon from '@mui/icons-material/VideocamOutlined';
import { AppBar, Badge, Box, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText,
  ListSubheader, Toolbar, Tooltip, Typography, useMediaQuery, useTheme } from '@mui/material';
import { AnimatePresence } from 'framer-motion';
import { type ReactNode, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { useNotifications } from '@/api/queries';
import { loggedOut, toggleTheme, useAppDispatch, useAppSelector } from '@/app/store';
import { Brand } from '@/components/Brand';
import { PageTransition } from '@/components/PageHeader';

const DRAWER = 248;

interface NavItem { to: string; label: string; icon: ReactNode; end?: boolean }
interface NavGroup { title?: string; items: NavItem[] }

const NAV: Record<string, NavGroup[]> = {
  citizen: [{
    items: [
      { to: '/app', label: 'Home', icon: <DashboardOutlinedIcon />, end: true },
      { to: '/app/report/new', label: 'Report damage', icon: <AddAPhotoOutlinedIcon /> },
      { to: '/app/live', label: 'Live camera', icon: <VideocamOutlinedIcon /> },
      { to: '/app/reports', label: 'My reports', icon: <ListAltOutlinedIcon /> },
      { to: '/app/nearby', label: 'Nearby damage', icon: <MapOutlinedIcon /> },
    ],
  }],
  dept_admin: [
    {
      items: [
        { to: '/admin', label: 'Dashboard', icon: <DashboardOutlinedIcon />, end: true },
        { to: '/admin/reports', label: 'Reports', icon: <FactCheckOutlinedIcon /> },
        { to: '/admin/map', label: 'Damage map', icon: <MapOutlinedIcon /> },
        { to: '/admin/insights', label: 'Insights', icon: <InsightsOutlinedIcon /> },
      ],
    },
    {
      title: 'Maintenance',
      items: [
        { to: '/admin/tasks', label: 'Tasks', icon: <AssignmentOutlinedIcon /> },
        { to: '/admin/teams', label: 'Teams', icon: <EngineeringOutlinedIcon /> },
      ],
    },
    { title: 'Field', items: [{ to: '/app/report/new', label: 'Report damage', icon: <AddAPhotoOutlinedIcon /> }] },
  ],
  super_admin: [
    {
      items: [
        { to: '/super', label: 'System overview', icon: <DashboardOutlinedIcon />, end: true },
        { to: '/admin/reports', label: 'All reports', icon: <FactCheckOutlinedIcon /> },
        { to: '/admin/map', label: 'Damage map', icon: <MapOutlinedIcon /> },
        { to: '/admin/tasks', label: 'Maintenance', icon: <AssignmentOutlinedIcon /> },
        { to: '/admin/insights', label: 'Insights', icon: <InsightsOutlinedIcon /> },
      ],
    },
    {
      title: 'Administration',
      items: [
        { to: '/super/cities', label: 'Cities', icon: <LocationCityOutlinedIcon /> },
        { to: '/super/departments', label: 'Departments', icon: <GroupsOutlinedIcon /> },
        { to: '/admin/teams', label: 'Teams', icon: <EngineeringOutlinedIcon /> },
        { to: '/super/users', label: 'Users', icon: <PeopleOutlineIcon /> },
        { to: '/super/roles', label: 'Roles & permissions', icon: <AdminPanelSettingsOutlinedIcon /> },
        { to: '/super/categories', label: 'Damage categories', icon: <CategoryOutlinedIcon /> },
      ],
    },
    {
      title: 'System',
      items: [
        { to: '/super/models', label: 'AI models', icon: <MemoryOutlinedIcon /> },
        { to: '/super/config', label: 'Configuration', icon: <TuneOutlinedIcon /> },
        { to: '/super/audit', label: 'Audit logs', icon: <HistoryOutlinedIcon /> },
      ],
    },
  ],
};

export function AppLayout() {
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up('md'));
  const [open, setOpen] = useState(false);
  const user = useAppSelector((s) => s.auth.user)!;
  const mode = useAppSelector((s) => s.ui.themeMode);
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: notes } = useNotifications();
  const groups = NAV[user.role] ?? NAV.citizen;

  const drawer = (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <Toolbar sx={{ px: 2 }}><Brand /></Toolbar>
      <Divider />
      <Box sx={{ flex: 1, overflowY: 'auto', px: 1, py: 1 }} component="nav" aria-label="Main navigation">
        {groups.map((g, gi) => (
          <List key={gi} dense subheader={g.title ? <ListSubheader disableSticky sx={{ bgcolor: 'transparent',
            lineHeight: '32px' }}>{g.title}</ListSubheader> : undefined}>
            {g.items.map((it) => (
              <ListItemButton key={it.to + it.label} component={NavLink} to={it.to} end={it.end}
                onClick={() => setOpen(false)} sx={{ mb: 0.25 }}>
                <ListItemIcon sx={{ minWidth: 36 }}>{it.icon}</ListItemIcon>
                <ListItemText primary={it.label} />
              </ListItemButton>
            ))}
          </List>
        ))}
      </Box>
      <Divider />
      <Box sx={{ p: 2 }}>
        <Typography variant="subtitle2" noWrap>{user.full_name}</Typography>
        <Typography variant="caption" color="text.secondary" noWrap component="div">{user.email}</Typography>
        <Typography variant="caption" color="text.secondary">{user.role.replace('_', ' ')}</Typography>
      </Box>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar position="fixed" color="inherit" elevation={0}
        sx={{ borderBottom: 1, borderColor: 'divider', ml: { md: `${DRAWER}px` }, width: { md: `calc(100% - ${DRAWER}px)` } }}>
        <Toolbar sx={{ gap: 1 }}>
          {!desktop && (
            <IconButton edge="start" onClick={() => setOpen(true)} aria-label="Open navigation"><MenuIcon /></IconButton>
          )}
          {!desktop && <Brand compact />}
          <Box sx={{ flex: 1 }} />
          <Tooltip title={mode === 'light' ? 'Dark mode' : 'Light mode'}>
            <IconButton onClick={() => dispatch(toggleTheme())} aria-label="Toggle colour theme">
              {mode === 'light' ? <DarkModeOutlinedIcon /> : <LightModeOutlinedIcon />}
            </IconButton>
          </Tooltip>
          <Tooltip title="Notifications">
            <IconButton onClick={() => navigate('/notifications')} aria-label={`Notifications, ${notes?.unread ?? 0} unread`}>
              <Badge badgeContent={notes?.unread ?? 0} color="secondary"><NotificationsOutlinedIcon /></Badge>
            </IconButton>
          </Tooltip>
          <Tooltip title="Sign out">
            <IconButton onClick={() => { dispatch(loggedOut()); navigate('/login'); }} aria-label="Sign out">
              <LogoutOutlinedIcon />
            </IconButton>
          </Tooltip>
        </Toolbar>
      </AppBar>
      <Box component="aside" sx={{ width: { md: DRAWER }, flexShrink: { md: 0 } }}>
        <Drawer variant={desktop ? 'permanent' : 'temporary'} open={desktop || open} onClose={() => setOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{ '& .MuiDrawer-paper': { width: DRAWER, boxSizing: 'border-box', borderColor: 'divider' } }}>
          {drawer}
        </Drawer>
      </Box>
      <Box component="main" sx={{ flex: 1, minWidth: 0, px: { xs: 2, md: 4 }, py: 3, mt: 8 }}>
        <AnimatePresence mode="wait">
          <PageTransition key={location.pathname}>
            <Outlet />
          </PageTransition>
        </AnimatePresence>
      </Box>
    </Box>
  );
}
