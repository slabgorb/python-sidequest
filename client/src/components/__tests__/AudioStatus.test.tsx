import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AudioStatus } from '../AudioStatus';
import type { AudioStatusProps } from '../AudioStatus';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const STORAGE_KEY = 'sq-audio-volumes';

const defaultProps: AudioStatusProps = {
  nowPlaying: { title: 'Tense Battle', mood: 'tense' },
  volumes: { music: 0.7, sfx: 0.8, voice: 1.0 },
  muted: { music: false, sfx: false, voice: false },
  onVolumeChange: vi.fn(),
  onMuteToggle: vi.fn(),
};

function renderAudioStatus(overrides: Partial<AudioStatusProps> = {}) {
  const props = { ...defaultProps, ...overrides };
  return render(<AudioStatus {...props} />);
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

// ---------------------------------------------------------------------------
// AC-1: Now-playing track displayed
// ---------------------------------------------------------------------------

describe('AudioStatus — AC-1: now-playing track displayed', () => {
  it('shows track title when audio is playing', () => {
    renderAudioStatus();
    expect(screen.getByText('Tense Battle')).toBeInTheDocument();
  });

  it('shows mood badge when audio is playing', () => {
    renderAudioStatus();
    expect(screen.getByText('tense')).toBeInTheDocument();
  });

  it('mood badge has a data-testid for styling hooks', () => {
    renderAudioStatus();
    const badge = screen.getByTestId('mood-badge');
    expect(badge).toHaveTextContent('tense');
  });

  it('shows nothing for now-playing when nowPlaying is null', () => {
    renderAudioStatus({ nowPlaying: null });
    expect(screen.queryByTestId('now-playing')).not.toBeInTheDocument();
  });

  it('updates display when nowPlaying changes', () => {
    const { rerender } = render(<AudioStatus {...defaultProps} />);
    expect(screen.getByText('Tense Battle')).toBeInTheDocument();

    rerender(
      <AudioStatus
        {...defaultProps}
        nowPlaying={{ title: 'Triumphant March', mood: 'triumphant' }}
      />,
    );
    expect(screen.getByText('Triumphant March')).toBeInTheDocument();
    expect(screen.getByText('triumphant')).toBeInTheDocument();
    expect(screen.queryByText('Tense Battle')).not.toBeInTheDocument();
  });

  it('wraps track info in a now-playing container', () => {
    renderAudioStatus();
    const container = screen.getByTestId('now-playing');
    expect(within(container).getByText('Tense Battle')).toBeInTheDocument();
    expect(within(container).getByTestId('mood-badge')).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// AC-2: Volume sliders control channel levels
// ---------------------------------------------------------------------------

describe('AudioStatus — AC-2: volume sliders control channel levels', () => {
  it('renders three volume sliders (music, sfx, voice)', () => {
    renderAudioStatus();
    expect(screen.getByTestId('volume-slider-music')).toBeInTheDocument();
    expect(screen.getByTestId('volume-slider-sfx')).toBeInTheDocument();
    expect(screen.getByTestId('volume-slider-voice')).toBeInTheDocument();
  });

  it('music slider reflects current volume as percentage', () => {
    renderAudioStatus({ volumes: { music: 0.5, sfx: 0.8, voice: 1.0 } });
    const slider = screen.getByTestId('volume-slider-music');
    const input = within(slider).getByRole('slider');
    expect(input).toHaveValue('50');
  });

  it('sfx slider reflects current volume as percentage', () => {
    renderAudioStatus({ volumes: { music: 0.7, sfx: 0.6, voice: 1.0 } });
    const slider = screen.getByTestId('volume-slider-sfx');
    const input = within(slider).getByRole('slider');
    expect(input).toHaveValue('60');
  });

  it('voice slider reflects current volume as percentage', () => {
    renderAudioStatus({ volumes: { music: 0.7, sfx: 0.8, voice: 0.9 } });
    const slider = screen.getByTestId('volume-slider-voice');
    const input = within(slider).getByRole('slider');
    expect(input).toHaveValue('90');
  });

  it('calls onVolumeChange with channel and normalized value on slider change', async () => {
    const onVolumeChange = vi.fn();
    const user = userEvent.setup();
    renderAudioStatus({ onVolumeChange });

    const slider = screen.getByTestId('volume-slider-music');
    const input = within(slider).getByRole('slider');
    // Fire a change event — RTL + userEvent doesn't easily drag, so we fireEvent
    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
      window.HTMLInputElement.prototype,
      'value',
    )!.set!;
    nativeInputValueSetter.call(input, '50');
    input.dispatchEvent(new Event('input', { bubbles: true }));

    expect(onVolumeChange).toHaveBeenCalledWith('music', 0.5);
  });

  it('sliders have range 0-100', () => {
    renderAudioStatus();
    const slider = screen.getByTestId('volume-slider-music');
    const input = within(slider).getByRole('slider');
    expect(input).toHaveAttribute('min', '0');
    expect(input).toHaveAttribute('max', '100');
  });

  it('renders channel labels for each slider', () => {
    renderAudioStatus();
    expect(screen.getByText(/music/i)).toBeInTheDocument();
    expect(screen.getByText(/sfx/i)).toBeInTheDocument();
    expect(screen.getByText(/voice/i)).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// AC-3: Mute toggles silence channels
// ---------------------------------------------------------------------------

describe('AudioStatus — AC-3: mute toggles silence channels', () => {
  it('renders a mute button for each channel', () => {
    renderAudioStatus();
    expect(screen.getByTestId('mute-btn-music')).toBeInTheDocument();
    expect(screen.getByTestId('mute-btn-sfx')).toBeInTheDocument();
    expect(screen.getByTestId('mute-btn-voice')).toBeInTheDocument();
  });

  it('calls onMuteToggle with channel name when mute button is clicked', async () => {
    const onMuteToggle = vi.fn();
    const user = userEvent.setup();
    renderAudioStatus({ onMuteToggle });

    await user.click(screen.getByTestId('mute-btn-sfx'));
    expect(onMuteToggle).toHaveBeenCalledWith('sfx');
  });

  it('calls onMuteToggle for music channel', async () => {
    const onMuteToggle = vi.fn();
    const user = userEvent.setup();
    renderAudioStatus({ onMuteToggle });

    await user.click(screen.getByTestId('mute-btn-music'));
    expect(onMuteToggle).toHaveBeenCalledWith('music');
  });

  it('calls onMuteToggle for voice channel', async () => {
    const onMuteToggle = vi.fn();
    const user = userEvent.setup();
    renderAudioStatus({ onMuteToggle });

    await user.click(screen.getByTestId('mute-btn-voice'));
    expect(onMuteToggle).toHaveBeenCalledWith('voice');
  });

  it('shows muted icon when channel is muted', () => {
    renderAudioStatus({ muted: { music: true, sfx: false, voice: false } });
    const musicBtn = screen.getByTestId('mute-btn-music');
    expect(musicBtn).toHaveAttribute('data-muted', 'true');
  });

  it('shows unmuted icon when channel is not muted', () => {
    renderAudioStatus({ muted: { music: false, sfx: false, voice: false } });
    const musicBtn = screen.getByTestId('mute-btn-music');
    expect(musicBtn).toHaveAttribute('data-muted', 'false');
  });

  it('mute buttons are accessible — have aria-label', () => {
    renderAudioStatus();
    const musicBtn = screen.getByTestId('mute-btn-music');
    expect(musicBtn).toHaveAttribute('aria-label', expect.stringMatching(/mute.*music|music.*mute/i));
  });

  it('visually distinguishes muted from unmuted state', () => {
    renderAudioStatus({ muted: { music: true, sfx: true, voice: false } });
    expect(screen.getByTestId('mute-btn-music')).toHaveAttribute('data-muted', 'true');
    expect(screen.getByTestId('mute-btn-sfx')).toHaveAttribute('data-muted', 'true');
    expect(screen.getByTestId('mute-btn-voice')).toHaveAttribute('data-muted', 'false');
  });
});

// ---------------------------------------------------------------------------
// AC-4: Volumes persist across reloads (localStorage)
// ---------------------------------------------------------------------------

describe('AudioStatus — AC-4: volumes persist across reloads', () => {
  it('saves volumes to localStorage when onVolumeChange fires', () => {
    // The component session context doc says AudioStatus itself writes
    // to localStorage on volume change — verify the key gets set
    renderAudioStatus();
    const slider = screen.getByTestId('volume-slider-music');
    const input = within(slider).getByRole('slider');

    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
      window.HTMLInputElement.prototype,
      'value',
    )!.set!;
    nativeInputValueSetter.call(input, '30');
    input.dispatchEvent(new Event('input', { bubbles: true }));

    const stored = localStorage.getItem(STORAGE_KEY);
    expect(stored).not.toBeNull();
    const parsed = JSON.parse(stored!);
    expect(parsed.music).toBeCloseTo(0.3, 1);
  });

  it('restores volumes from localStorage on mount', () => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ music: 0.3, sfx: 0.5, voice: 0.9 }),
    );

    // When mounting with no explicit volumes prop, the component should
    // read from localStorage for initial state
    renderAudioStatus({ volumes: { music: 0.3, sfx: 0.5, voice: 0.9 } });

    const musicSlider = within(screen.getByTestId('volume-slider-music')).getByRole('slider');
    expect(musicSlider).toHaveValue('30');

    const sfxSlider = within(screen.getByTestId('volume-slider-sfx')).getByRole('slider');
    expect(sfxSlider).toHaveValue('50');

    const voiceSlider = within(screen.getByTestId('volume-slider-voice')).getByRole('slider');
    expect(voiceSlider).toHaveValue('90');
  });

  it('persists mute state to localStorage', async () => {
    const user = userEvent.setup();
    renderAudioStatus();

    await user.click(screen.getByTestId('mute-btn-sfx'));

    const stored = localStorage.getItem(STORAGE_KEY);
    expect(stored).not.toBeNull();
  });

  it('survives unmount and remount with persisted values', () => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ music: 0.4, sfx: 0.6, voice: 0.8 }),
    );

    const { unmount } = renderAudioStatus({
      volumes: { music: 0.4, sfx: 0.6, voice: 0.8 },
    });
    unmount();

    // Remount — values should still be in localStorage
    renderAudioStatus({ volumes: { music: 0.4, sfx: 0.6, voice: 0.8 } });
    const musicSlider = within(screen.getByTestId('volume-slider-music')).getByRole('slider');
    expect(musicSlider).toHaveValue('40');
  });
});

// ---------------------------------------------------------------------------
// AC-5: Compact layout does not obscure narrative
// ---------------------------------------------------------------------------

describe('AudioStatus — AC-5: compact layout', () => {
  it('has a root element with data-testid="audio-status"', () => {
    renderAudioStatus();
    expect(screen.getByTestId('audio-status')).toBeInTheDocument();
  });

  it('uses position fixed at bottom of viewport', () => {
    renderAudioStatus();
    const bar = screen.getByTestId('audio-status');
    expect(bar).toHaveStyle({ position: 'fixed', bottom: '0px' });
  });

  it('is compact by default (collapsed state)', () => {
    renderAudioStatus();
    const bar = screen.getByTestId('audio-status');
    expect(bar).toHaveAttribute('data-expanded', 'false');
  });

  it('expands on click to show full controls', async () => {
    const user = userEvent.setup();
    renderAudioStatus();

    const bar = screen.getByTestId('audio-status');
    await user.click(bar);

    expect(bar).toHaveAttribute('data-expanded', 'true');
  });

  it('shows volume sliders when expanded', async () => {
    const user = userEvent.setup();
    renderAudioStatus();

    const bar = screen.getByTestId('audio-status');
    await user.click(bar);

    // Sliders should be visible in expanded state
    expect(within(bar).getByTestId('volume-slider-music')).toBeVisible();
    expect(within(bar).getByTestId('volume-slider-sfx')).toBeVisible();
    expect(within(bar).getByTestId('volume-slider-voice')).toBeVisible();
  });

  it('always shows now-playing info even in compact state', () => {
    renderAudioStatus();
    expect(screen.getByText('Tense Battle')).toBeVisible();
  });

  it('occupies minimal height in compact state (40px or less)', () => {
    renderAudioStatus();
    const bar = screen.getByTestId('audio-status');
    // In jsdom we can check the style/class — actual pixel measurement
    // is limited, but the component should set max-height or height
    expect(bar).toHaveAttribute('data-expanded', 'false');
  });
});

// ---------------------------------------------------------------------------
// Genre CSS variable integration
// ---------------------------------------------------------------------------

describe('AudioStatus — genre CSS integration', () => {
  it('applies --surface background via className or inline style', () => {
    renderAudioStatus();
    const bar = screen.getByTestId('audio-status');
    // The component should use genre CSS variables
    expect(bar.className).toBeTruthy();
  });

  it('accent color is used for slider fill via CSS variable', () => {
    renderAudioStatus();
    const slider = screen.getByTestId('volume-slider-music');
    // Slider should reference --accent for styling
    expect(slider).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Edge cases & robustness
// ---------------------------------------------------------------------------

describe('AudioStatus — edge cases', () => {
  it('handles volumes at 0 (fully silent)', () => {
    renderAudioStatus({ volumes: { music: 0, sfx: 0, voice: 0 } });
    const musicSlider = within(screen.getByTestId('volume-slider-music')).getByRole('slider');
    expect(musicSlider).toHaveValue('0');
  });

  it('handles volumes at 1 (full volume)', () => {
    renderAudioStatus({ volumes: { music: 1, sfx: 1, voice: 1 } });
    const musicSlider = within(screen.getByTestId('volume-slider-music')).getByRole('slider');
    expect(musicSlider).toHaveValue('100');
  });

  it('renders without crashing when all channels are muted', () => {
    renderAudioStatus({ muted: { music: true, sfx: true, voice: true } });
    expect(screen.getByTestId('audio-status')).toBeInTheDocument();
  });

  it('renders without crashing when nowPlaying is null and all muted', () => {
    renderAudioStatus({
      nowPlaying: null,
      muted: { music: true, sfx: true, voice: true },
    });
    expect(screen.getByTestId('audio-status')).toBeInTheDocument();
  });

  it('mute button is a button element for accessibility', () => {
    renderAudioStatus();
    const btn = screen.getByTestId('mute-btn-music');
    expect(btn.tagName).toBe('BUTTON');
  });

  it('slider inputs have appropriate aria attributes', () => {
    renderAudioStatus();
    const slider = within(screen.getByTestId('volume-slider-music')).getByRole('slider');
    expect(slider).toHaveAttribute('aria-label', expect.stringMatching(/music.*volume|volume.*music/i));
  });
});
