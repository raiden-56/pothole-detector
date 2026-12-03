import { Button } from '@mui/material';
import { Link } from 'react-router-dom';

import { EmptyState } from '@/components/States';
import { PublicLayout } from '@/layouts/PublicLayout';

export default function NotFound() {
  return (
    <PublicLayout>
      <EmptyState title="Page not found" description="The page you were looking for doesn't exist or has moved."
        action={<Button component={Link} to="/" variant="contained">Go home</Button>} />
    </PublicLayout>
  );
}
