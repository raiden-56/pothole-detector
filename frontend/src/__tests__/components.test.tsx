import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { Detection, Media, SeverityExplanation } from '@/api/types';
import { ModeBanner, SeverityExplanationCard } from '@/components/AiPanels';
import { DemoChip, SeverityChip, StatusChip } from '@/components/Chips';
import { DetectionViewer } from '@/components/DetectionViewer';
import { validateFiles } from '@/components/MediaPicker';
import { EmptyState } from '@/components/States';
import { StatusTimeline } from '@/components/StatusTimeline';
import { renderWithProviders } from '@/test/utils';

const media: Media = {
  id: 7, kind: 'image', content_type: 'image/jpeg', width: 640, height: 480, url: 'http://x/img.jpg', frame_index: null,
  timestamp_s: null, parent_media_id: null, task_id: null, created_at: '2026-01-01T00:00:00Z',
};
const det = (id: number, extra: Partial<Detection> = {}): Detection => ({
  id, media_id: 7, category_code: 'pothole', category_name: 'Pothole', category_color: '#C2410C', raw_label: 'pothole',
  confidence: 0.91, box: [10, 10, 100, 80], area_ratio: 0.02, visual: null, source: 'model', track_id: null,
  frame_index: null, timestamp_s: null, latitude: null, longitude: null, verified: null, ...extra,
});

describe('chips', () => {
  it('labels status and severity in words, not colour only', () => {
    renderWithProviders(<><StatusChip status="under_review" /><SeverityChip severity="critical" score={81.2} /><DemoChip /></>);
    expect(screen.getByText('Under review')).toBeInTheDocument();
    expect(screen.getByText('Critical · 81')).toBeInTheDocument();
    expect(screen.getByText('DEMO')).toBeInTheDocument();
  });
  it('shows "Not assessed" when there is no severity', () => {
    renderWithProviders(<SeverityChip severity={null} />);
    expect(screen.getByText('Not assessed')).toBeInTheDocument();
  });
});

describe('ModeBanner', () => {
  it('states clearly that demo mode produced no detections', () => {
    renderWithProviders(<ModeBanner mode="demo" />);
    expect(screen.getByText(/no detections produced/i)).toBeInTheDocument();
  });
  it('flags seeded demo data separately from AI output', () => {
    renderWithProviders(<ModeBanner mode="model" isDemo />);
    expect(screen.getByText('Demo data')).toBeInTheDocument();
    expect(screen.getByText(/not model output/i)).toBeInTheDocument();
  });
  it('renders nothing for real model output without a message', () => {
    const { container } = renderWithProviders(<ModeBanner mode="model" />);
    expect(container.querySelector('.MuiAlert-root')).toBeNull();
  });
});

describe('DetectionViewer', () => {
  it('draws one box per detection on this image only', () => {
    renderWithProviders(<DetectionViewer media={media}
      detections={[det(1), det(2, { box: [200, 200, 300, 300] }), det(3, { media_id: 99 })]} />);
    expect(screen.getAllByTestId('detection-box')).toHaveLength(2);
    expect(screen.getByText('2 boxes on this image')).toBeInTheDocument();
  });
  it('dashes rejected detections', () => {
    renderWithProviders(<DetectionViewer media={media} detections={[det(1, { verified: false })]} />);
    expect(screen.getByTestId('detection-box')).toHaveAttribute('stroke-dasharray');
  });
});

describe('SeverityExplanationCard', () => {
  it('lists reasons and factor scores', () => {
    const exp: SeverityExplanation = {
      summary: 's', reasons: ['Highest-scoring damage: Pothole', 'Total 80 → critical'],
      factors: [{ category: 'pothole', category_name: 'Pothole', confidence: 0.9, category_weight: 1, area_ratio: 0.12,
        area_factor: 1, visual_factor: 1.1, score: 80 }],
      thresholds: { critical: 75, high: 55, medium: 30 }, disclaimer: 'Inspection-priority estimate',
    };
    renderWithProviders(<SeverityExplanationCard explanation={exp} />);
    expect(screen.getByText('Total 80 → critical')).toBeInTheDocument();
    expect(screen.getByText('12.0%')).toBeInTheDocument();
    expect(screen.getByText('Inspection-priority estimate')).toBeInTheDocument();
  });
});

describe('StatusTimeline & EmptyState', () => {
  it('renders history in order with notes', () => {
    renderWithProviders(<StatusTimeline history={[
      { id: 1, from_status: null, to_status: 'submitted', changed_by_id: null, note: null, created_at: '2026-01-01T00:00:00Z' },
      { id: 2, from_status: 'submitted', to_status: 'verified', changed_by_id: 2, note: 'Checked', created_at: '2026-01-02T00:00:00Z' },
    ]} />);
    const items = screen.getAllByRole('listitem');
    expect(items[0]).toHaveTextContent('Submitted');
    expect(items[1]).toHaveTextContent('Verified');
    expect(screen.getByText('Checked')).toBeInTheDocument();
  });
  it('empty state is announced', () => {
    renderWithProviders(<EmptyState title="Nothing here" />);
    expect(screen.getByRole('status')).toHaveTextContent('Nothing here');
  });
});

describe('validateFiles (client-side upload checks)', () => {
  const limits = { maxFiles: 3, maxImageMb: 1, maxVideoMb: 5, allowVideo: true };
  const file = (name: string, type: string, size: number) => new File([new Uint8Array(size)], name, { type });
  it('accepts valid photos', () => {
    expect(validateFiles([file('a.jpg', 'image/jpeg', 100)], limits)).toBeNull();
  });
  it('rejects wrong types, too many, too large and mixed media', () => {
    expect(validateFiles([file('a.gif', 'image/gif', 10)], limits)).toMatch(/JPEG/);
    expect(validateFiles(Array(4).fill(file('a.jpg', 'image/jpeg', 1)), limits)).toMatch(/At most 3/);
    expect(validateFiles([file('a.jpg', 'image/jpeg', 2 * 1024 * 1024)], limits)).toMatch(/under 1 MB/);
    expect(validateFiles([file('v.mp4', 'video/mp4', 10), file('a.jpg', 'image/jpeg', 10)], limits)).toMatch(/single video/);
    expect(validateFiles([file('v.mp4', 'video/mp4', 10)], { ...limits, allowVideo: false })).toMatch(/not accepted/);
  });
});
