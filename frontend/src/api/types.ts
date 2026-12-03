export type Role = 'citizen' | 'dept_admin' | 'super_admin';
export type ReportStatus =
  | 'submitted' | 'ai_processing' | 'under_review' | 'verified'
  | 'assigned' | 'in_progress' | 'repaired' | 'rejected';
export type Severity = 'critical' | 'high' | 'medium' | 'low';
export type DetectionMode = 'model' | 'demo' | 'unavailable' | 'pending';

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: Role;
  permissions: string[];
  department_id: number | null;
  city_id: number | null;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ReportListItem {
  id: number;
  reference: string;
  status: ReportStatus;
  severity: Severity | null;
  severity_score: number | null;
  detection_mode: DetectionMode;
  source: string;
  is_demo: boolean;
  is_anonymous: boolean;
  latitude: number | null;
  longitude: number | null;
  categories: string[];
  detection_count: number;
  thumbnail_url: string | null;
  city_id: number | null;
  department_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface Media {
  id: number;
  kind: 'image' | 'video' | 'annotated' | 'frame' | 'before' | 'after' | 'progress';
  content_type: string;
  width: number | null;
  height: number | null;
  url: string;
  frame_index: number | null;
  timestamp_s: number | null;
  parent_media_id: number | null;
  task_id: number | null;
  created_at: string;
}

export interface Detection {
  id: number;
  media_id: number | null;
  category_code: string;
  category_name: string;
  category_color: string;
  raw_label: string;
  confidence: number;
  box: [number, number, number, number];
  area_ratio: number;
  visual: { dark_ratio?: number; edge_density?: number } | null;
  source: 'model' | 'manual' | 'demo_seed';
  track_id: number | null;
  frame_index: number | null;
  timestamp_s: number | null;
  latitude: number | null;
  longitude: number | null;
  verified: boolean | null;
}

export interface HistoryItem {
  id: number;
  from_status: string | null;
  to_status: string;
  changed_by_id: number | null;
  note: string | null;
  created_at: string;
}

export interface SeverityFactor {
  category: string;
  category_name: string;
  confidence: number;
  category_weight: number;
  area_ratio: number;
  area_factor: number;
  visual_factor: number;
  score: number;
}

export interface SeverityExplanation {
  summary: string;
  reasons?: string[];
  factors: SeverityFactor[];
  thresholds?: { critical: number; high: number; medium: number };
  count_bonus?: number;
  disclaimer?: string;
}

export interface AiSummary {
  generator: string;
  headline: string;
  damage_count: number;
  categories: { name: string; count: number }[];
  severity: Severity | null;
  severity_score: number | null;
  location: { latitude: number; longitude: number; address: string | null } | null;
  suggested_action: { title: string; detail: string };
  text: string;
  narrative: string | null;
  detection_mode: DetectionMode;
}

export interface ReportDetail extends ReportListItem {
  description: string | null;
  location: {
    latitude: number; longitude: number; accuracy_m: number | null; source: string;
    address: string | null; captured_at: string | null;
  } | null;
  severity_explanation: SeverityExplanation | null;
  ai_summary: AiSummary | null;
  ai_message: string | null;
  model_version: string | null;
  reviewer_notes: string | null;
  duplicate_of_id: number | null;
  road_id: number | null;
  media: Media[];
  detections: Detection[];
  history: HistoryItem[];
  can_manage: boolean;
  active_task_id: number | null;
}

export interface DuplicateSuggestion {
  id: number;
  report_id: number;
  duplicate_of_id: number;
  duplicate_of_reference: string;
  duplicate_of_status: string;
  score: number;
  distance_m: number;
  hash_distance: number | null;
  reasons: Record<string, unknown>;
  status: 'suggested' | 'confirmed' | 'dismissed';
  created_at: string;
}

export interface Notification {
  id: number;
  title: string;
  body: string;
  kind: string;
  report_id: number | null;
  task_id: number | null;
  is_read: boolean;
  created_at: string;
}

export interface TeamMember { id?: number; name: string; phone?: string | null; role?: string | null }
export interface Team {
  id: number;
  name: string;
  department_id: number;
  lead_user_id: number | null;
  phone: string | null;
  specialization: string | null;
  is_active: boolean;
  members: TeamMember[];
  open_tasks: number;
}

export type TaskStatus = 'pending' | 'in_progress' | 'completed' | 'verified' | 'cancelled';
export interface Task {
  id: number;
  report_id: number;
  report_reference: string;
  report_status: ReportStatus;
  report_severity: Severity | null;
  latitude: number | null;
  longitude: number | null;
  team_id: number | null;
  team_name: string | null;
  priority: Severity;
  status: TaskStatus;
  due_date: string | null;
  is_overdue: boolean;
  notes: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  verified_at: string | null;
}
export interface TaskDetail extends Task {
  updates: { id: number; kind: string; note: string | null; status: string | null; media_url: string | null;
    created_at: string; author_id: number | null }[];
  before_images: string[];
  after_images: string[];
}

export interface Category {
  id: number; code: string; name: string; description: string; severity_weight: number;
  model_aliases: string[]; color: string; is_active: boolean;
}
export interface City {
  id: number; name: string; state: string | null; country: string; center_lat: number; center_lon: number;
  radius_km: number; is_active: boolean; created_at: string;
}
export interface Department {
  id: number; name: string; city_id: number; contact_email: string | null; contact_phone: string | null;
  is_active: boolean; created_at: string;
}

export interface Overview {
  totals: {
    reports: number; open: number; repaired: number; rejected: number; awaiting_review: number;
    critical_open: number; overdue_tasks: number; avg_repair_hours: number | null;
  };
  by_status: Record<string, number>;
  by_severity: Record<string, number>;
  by_category: { code: string; name: string; color: string; count: number }[];
  by_detection_mode: Record<string, number>;
  timeseries: { date: string; reported: number; repaired: number }[];
  departments?: { department_id: number; name: string; total: number; open: number; repaired: number }[];
  counts?: Record<string, number>;
}

export interface Hotspot {
  key: string; label: string; latitude: number; longitude: number; reports: number; open: number;
  repeat_after_repair: number; trend_per_month: number | null; priority_score: number;
  recommendation: string; last_reported: string;
}
export interface Predictive {
  method: string;
  description: string;
  data_sufficiency: { reports_analysed: number; history_months: number; trend_available: boolean;
    note: string | null };
  hotspots: Hotspot[];
}

export interface ModelEvaluation {
  id: number; dataset: string; split: string; precision: number; recall: number; map50: number;
  map50_95: number; num_images: number | null; per_class: Record<string, Record<string, number | null>>;
  notes: string | null; evaluated_at: string;
}
export interface ModelVersion {
  id: number; name: string; version: string; framework: string; architecture: string | null;
  file_uri: string | null; classes: string[]; input_size: number; training_data: string | null;
  notes: string | null; is_active: boolean; created_at: string; evaluations: ModelEvaluation[];
}

export interface GeoFeature {
  type: 'Feature';
  geometry: { type: 'Point'; coordinates: [number, number] };
  properties: {
    id: number; reference: string; status: ReportStatus; severity: Severity | null; severity_score: number | null;
    detection_mode: DetectionMode; is_demo: boolean; categories: string[]; detection_count: number;
    created_at: string; distance_m?: number;
  };
}
export interface FeatureCollection { type: 'FeatureCollection'; features: GeoFeature[] }

export interface LiveDetection {
  label: string; confidence: number; box: [number, number, number, number]; category_code: string | null;
  category_name: string; color: string;
}
export interface LiveResult {
  mode: DetectionMode; message: string | null; image: { width: number; height: number } | null;
  detections: LiveDetection[]; inference_ms: number | null;
}
