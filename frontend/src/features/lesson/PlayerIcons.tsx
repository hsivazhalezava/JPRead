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
export const CloseIcon = () => (
  <Icon path="M6.4 5 5 6.4 10.6 12 5 17.6 6.4 19 12 13.4 17.6 19 19 17.6 13.4 12 19 6.4 17.6 5 12 10.6z" />
);
