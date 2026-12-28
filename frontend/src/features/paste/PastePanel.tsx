import { useNavigate } from 'react-router';
import { Button } from '../../components/Button';
import { SidePanel } from '../../components/SidePanel';
import { AppRoute } from '../../utils/routes';
import { PasteForm } from './PasteForm';
import { usePasteForm } from './usePasteForm';

interface PastePanelProps {
  open: boolean;
  onClose: () => void;
}

export const PastePanel = ({ open, onClose }: PastePanelProps) => {
  const navigate = useNavigate();
  const form = usePasteForm(() => navigate(AppRoute.TODAY)); // Today shows the progress
  return (
    <SidePanel
      title="Paste your own text"
      note="It becomes a private lesson, kept in your Library only."
      open={open}
      onClose={onClose}
    >
      <PasteForm form={form}>
        <Button variant="link" onClick={onClose}>
          Cancel
        </Button>
        <Button variant="primary" type="submit" busy={form.busy} disabled={!form.canSubmit}>
          Make lesson
        </Button>
      </PasteForm>
    </SidePanel>
  );
};
