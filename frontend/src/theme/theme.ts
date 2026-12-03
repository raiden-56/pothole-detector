import { alpha, createTheme, type PaletteMode, type ThemeOptions } from '@mui/material/styles';

/** Charcoal · off-white · muted green · orange. No gradients, no purple. */
export const brand = {
  charcoal: '#2B2F33',
  charcoalSoft: '#3A3F44',
  offWhite: '#F7F6F2',
  paper: '#FFFFFF',
  green: '#5B8C5A',
  greenDark: '#44703F',
  orange: '#D9822B',
  orangeDark: '#B5651A',
  line: '#E4E1D8',
};

export const severityColor: Record<string, string> = {
  critical: '#B42318',
  high: '#D9822B',
  medium: '#C9A227',
  low: '#5B8C5A',
};

export function buildTheme(mode: PaletteMode) {
  const dark = mode === 'dark';
  const options: ThemeOptions = {
    palette: {
      mode,
      primary: { main: dark ? '#8DB78B' : brand.green, dark: brand.greenDark, contrastText: '#FFFFFF' },
      secondary: { main: brand.orange, dark: brand.orangeDark, contrastText: '#FFFFFF' },
      error: { main: '#B42318' },
      warning: { main: '#B5651A' },
      success: { main: brand.green },
      background: dark
        ? { default: '#1E2124', paper: '#272B2F' }
        : { default: brand.offWhite, paper: brand.paper },
      text: dark
        ? { primary: '#ECEAE4', secondary: '#A9A69E' }
        : { primary: brand.charcoal, secondary: '#5F625F' },
      divider: dark ? '#3A3F44' : brand.line,
    },
    shape: { borderRadius: 10 },
    typography: {
      fontFamily: '"IBM Plex Sans", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
      h1: { fontSize: '2.4rem', fontWeight: 600, letterSpacing: '-0.02em' },
      h2: { fontSize: '1.9rem', fontWeight: 600, letterSpacing: '-0.015em' },
      h3: { fontSize: '1.5rem', fontWeight: 600 },
      h4: { fontSize: '1.3rem', fontWeight: 600 },
      h5: { fontSize: '1.1rem', fontWeight: 600 },
      h6: { fontSize: '1rem', fontWeight: 600 },
      subtitle2: { fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600 },
      overline: { fontWeight: 600, letterSpacing: '0.06em' },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          body: { WebkitFontSmoothing: 'antialiased' },
          'code, .mono': { fontFamily: '"IBM Plex Mono", ui-monospace, monospace' },
        },
      },
      MuiButton: { defaultProps: { disableElevation: true } },
      MuiPaper: {
        defaultProps: { elevation: 0 },
        styleOverrides: { outlined: { borderColor: dark ? '#3A3F44' : brand.line } },
      },
      MuiCard: {
        defaultProps: { variant: 'outlined' },
        styleOverrides: { root: { borderColor: dark ? '#3A3F44' : brand.line } },
      },
      MuiChip: { styleOverrides: { root: { fontWeight: 600 } } },
      MuiTableCell: {
        styleOverrides: {
          head: { fontWeight: 600, color: dark ? '#A9A69E' : '#5F625F', fontSize: '0.8rem' },
        },
      },
      MuiTextField: { defaultProps: { size: 'small' } },
      MuiSelect: { defaultProps: { size: 'small' } },
      MuiListItemButton: {
        styleOverrides: {
          root: ({ theme }) => ({
            borderRadius: 8,
            '&.active': {
              backgroundColor: alpha(theme.palette.primary.main, 0.14),
              color: theme.palette.mode === 'dark' ? theme.palette.primary.main : brand.greenDark,
              '& .MuiListItemIcon-root': { color: 'inherit' },
            },
          }),
        },
      },
      MuiTooltip: { defaultProps: { arrow: true } },
    },
  };
  return createTheme(options);
}
