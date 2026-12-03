import { Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, TextField } from '@mui/material';
import { useState } from 'react';

export function NoteDialog({ open, title, description, confirmLabel, required, onClose, onConfirm, busy }: {
  open: boolean; title: string; description?: string; confirmLabel: string; required?: boolean; busy?: boolean;
  onClose: () => void; onConfirm: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>{title}</DialogTitle>
      <DialogContent>
        {description && <DialogContentText sx={{ mb: 2 }}>{description}</DialogContentText>}
        <TextField
          autoFocus fullWidth multiline minRows={3} label={required ? 'Note (required)' : 'Note (optional)'}
          value={note} onChange={(e) => setNote(e.target.value)} inputProps={{ maxLength: 2000 }}
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button
          variant="contained" disabled={busy || (required && !note.trim())}
          onClick={() => { onConfirm(note.trim()); setNote(''); }}
        >
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
