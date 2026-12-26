import { useState } from 'react';
import { post, remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';

interface RemovableOptions {
  path: string;
  itemPath: (id: number) => string;
}

/** A list of the learner's, whose items can be removed, with undo for the last one. */
export const useRemovable = <T extends { id: number }>({ path, itemPath }: RemovableOptions) => {
  const { data, error, reload, setData } = useGet<T[]>(path);
  const { busy, error: changeError, run } = useAction();
  const [removed, setRemoved] = useState<T | null>(null);
  const items = data ?? [];

  return {
    data,
    error,
    reload,
    busy,
    changeError,
    removed,
    onRemove: (item: T) =>
      void run(async () => {
        await remove(itemPath(item.id));
        setData(items.filter((i) => i !== item));
        setRemoved(item);
      }),
    onUndo: (item: T) =>
      void run(async () => {
        await post<null>(apiPaths.undo, item);
        setData([...items, item].sort((a, b) => b.id - a.id)); // the newest first
        setRemoved(null);
      }),
  };
};
