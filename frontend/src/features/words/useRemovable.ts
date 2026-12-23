import { useState } from 'react';
import { post, remove } from '../../api/client';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';

interface RemovableOptions<T> {
  path: string;
  itemPath: (id: number) => string;
  /** The request that adds a removed item again. */
  addAgain: (item: T) => object;
}

/** A list of the learner's, whose items can be removed, with undo for the last one. */
export const useRemovable = <T extends { id: number }>({
  path,
  itemPath,
  addAgain,
}: RemovableOptions<T>) => {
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
        const added = await post<T>(path, addAgain(item));
        // A new id and date, so it is the newest.
        setData([added, ...items.filter((i) => i.id !== added.id)]);
        setRemoved(null);
      }),
  };
};
