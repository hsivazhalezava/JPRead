interface IconProps {
  path: string;
}

const Icon = ({ path }: IconProps) => {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={path} />
    </svg>
  );
};

export const PlayIcon = () => <Icon path="M8 5v14l11-7z" />;
export const PauseIcon = () => <Icon path="M7 5h4v14H7zM13 5h4v14h-4z" />;
export const PreviousIcon = () => <Icon path="M6 5h2v14H6zM20 5v14L9 12z" />;
export const NextIcon = () => <Icon path="M16 5h2v14h-2zM4 5v14l11-7z" />;
export const SoundIcon = () => (
  <Icon path="M3 9v6h4l5 5V4L7 9zM14 7.5v9a5 5 0 0 0 0-9zM14 3.2v2.1a7 7 0 0 1 0 13.4v2.1a9 9 0 0 0 0-17.6z" />
);
export const FullScreenIcon = () => (
  <Icon path="M4 4h6v2H6v4H4zM14 4h6v6h-2V6h-4zM4 14h2v4h4v2H4zM18 14h2v6h-6v-2h4z" />
);
export const ExitFullScreenIcon = () => (
  <Icon path="M8 4h2v6H4V8h4zM14 4h2v4h4v2h-6zM4 14h6v6H8v-4H4zM14 14h6v2h-4v4h-2z" />
);
export const ExclamationIcon = () => <Icon path="M10.75 5h2.5v9h-2.5zM10.75 16.5h2.5V19h-2.5z" />;
export const ChevronIcon = ({ up }: { up: boolean }) => (
  <Icon
    path={
      up ? 'M12 8l-7 7 1.4 1.4L12 10.8l5.6 5.6L19 15z' : 'M12 16l7-7-1.4-1.4L12 13.2 6.4 7.6 5 9z'
    }
  />
);
