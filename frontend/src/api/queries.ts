/** TanStack Query hooks — one place for every server interaction. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client';
import type {
  Category, City, Department, DuplicateSuggestion, FeatureCollection, ModelVersion, Notification, Overview, Page,
  Predictive, ReportDetail, ReportListItem, Task, TaskDetail, Team, User,
} from './types';

export type Filters = Record<string, string | number | boolean | undefined>;

export const qk = {
  reports: (f: Filters) => ['reports', f] as const,
  report: (id: number) => ['report', id] as const,
  duplicates: (id: number) => ['duplicates', id] as const,
  notifications: ['notifications'] as const,
  overview: (f: Filters) => ['overview', f] as const,
};

const ACTIVE = new Set(['submitted', 'ai_processing']);

export function useReports(filters: Filters, enabled = true) {
  return useQuery({
    queryKey: qk.reports(filters),
    queryFn: ({ signal }) => api.get<Page<ReportListItem>>('/reports', filters, signal),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useReport(id: number) {
  return useQuery({
    queryKey: qk.report(id),
    queryFn: ({ signal }) => api.get<ReportDetail>(`/reports/${id}`, undefined, signal),
    // Poll while the AI is still working on it
    refetchInterval: (q) => (q.state.data && ACTIVE.has(q.state.data.status) ? 2000 : false),
  });
}

export function useDuplicates(id: number, enabled: boolean) {
  return useQuery({
    queryKey: qk.duplicates(id),
    queryFn: () => api.get<DuplicateSuggestion[]>(`/reports/${id}/duplicates`),
    enabled,
  });
}

export function useInvalidateReport(id: number) {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: qk.report(id) });
    qc.invalidateQueries({ queryKey: ['reports'] });
    qc.invalidateQueries({ queryKey: qk.duplicates(id) });
  };
}

export function useReportAction<TBody>(id: number, build: (body: TBody) => Promise<unknown>) {
  const invalidate = useInvalidateReport(id);
  return useMutation({ mutationFn: build, onSuccess: invalidate });
}

export function useNotifications() {
  return useQuery({
    queryKey: qk.notifications,
    queryFn: () => api.get<{ items: Notification[]; unread: number }>('/notifications'),
    refetchInterval: 30_000,
  });
}

export function useMarkNotifications() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id?: number) => (id ? api.post(`/notifications/${id}/read`) : api.post('/notifications/read-all')),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.notifications }),
  });
}

export function useOverview(filters: Filters) {
  return useQuery({ queryKey: qk.overview(filters), queryFn: () => api.get<Overview>('/analytics/overview', filters) });
}
export function useSystemAnalytics(filters: Filters) {
  return useQuery({ queryKey: ['system', filters], queryFn: () => api.get<Overview>('/analytics/system', filters) });
}
export function usePredictive(filters: Filters) {
  return useQuery({ queryKey: ['predictive', filters], queryFn: () => api.get<Predictive>('/analytics/predictive', filters) });
}
export function useMyStats() {
  return useQuery({
    queryKey: ['my-stats'],
    queryFn: () => api.get<{ total: number; by_status: Record<string, number> }>('/analytics/me'),
  });
}

export function useMapReports(filters: Filters) {
  return useQuery({
    queryKey: ['map', filters],
    queryFn: () => api.get<FeatureCollection>('/map/reports', filters),
    placeholderData: keepPreviousData,
  });
}
export function useHeatmap(filters: Filters, enabled: boolean) {
  return useQuery({
    queryKey: ['heat', filters],
    queryFn: () => api.get<{ points: [number, number, number][] }>('/map/heatmap', filters),
    enabled,
  });
}
export function useNearby(lat?: number, lon?: number, radius = 1000, includeDemo = false) {
  return useQuery({
    queryKey: ['nearby', lat, lon, radius, includeDemo],
    queryFn: () => api.get<FeatureCollection>('/map/nearby', { lat, lon, radius_m: radius, include_demo: includeDemo }),
    enabled: lat !== undefined && lon !== undefined,
  });
}
export function useRoadStats(includeDemo: boolean) {
  return useQuery({
    queryKey: ['roads', includeDemo],
    queryFn: () => api.get<{ roads: { road_id: number; name: string; total: number; open: number; repaired: number;
      worst_severity: string | null; open_per_km: number | null }[]; postgis: boolean }>('/map/roads',
      { include_demo: includeDemo }),
  });
}

export function useCategories() {
  return useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/admin/categories'), staleTime: 300_000 });
}
export function useCities() {
  return useQuery({ queryKey: ['cities'], queryFn: () => api.get<City[]>('/admin/cities'), staleTime: 60_000 });
}
export function useDepartments() {
  return useQuery({ queryKey: ['departments'], queryFn: () => api.get<Department[]>('/admin/departments'),
    staleTime: 60_000 });
}
export function useTeams(enabled = true) {
  return useQuery({ queryKey: ['teams'], queryFn: () => api.get<Team[]>('/maintenance/teams'), enabled });
}
export function useTasks(filters: Filters) {
  return useQuery({ queryKey: ['tasks', filters], queryFn: () => api.get<Page<Task>>('/maintenance/tasks', filters),
    placeholderData: keepPreviousData });
}
export function useTask(id: number) {
  return useQuery({ queryKey: ['task', id], queryFn: () => api.get<TaskDetail>(`/maintenance/tasks/${id}`) });
}
export function useUsers(filters: Filters) {
  return useQuery({ queryKey: ['users', filters], queryFn: () => api.get<Page<User>>('/users', filters),
    placeholderData: keepPreviousData });
}
export function useModels() {
  return useQuery({ queryKey: ['models'], queryFn: () => api.get<ModelVersion[]>('/models') });
}
export function useAiStatus() {
  return useQuery({ queryKey: ['ai-status'], queryFn: () => api.get<Record<string, unknown>>('/inference/status'),
    staleTime: 30_000 });
}
