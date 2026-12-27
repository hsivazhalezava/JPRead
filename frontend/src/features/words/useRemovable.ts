import { useState } from 'react';
import { post, remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';

interface RemovableOptions {
  path: string;
  itemPath: (id: number) => string;
}

/** A list of the learner's, whose items can be removed. A removed one keeps its place, so that it
 *  can be brought back, until the list is opened again. */
export const useRemovable = <T extends { id: number }>({ path, itemPath }: RemovableOptions) => {
  const { data, error, reload } = useGet<T[]>(path);
  const { busy, error: changeError, run } = useAction();
  const [removed, setRemoved] = useState<number[]>([]);
  const isRemoved = ({ id }: T) => removed.includes(id);

  return {
    /** With the removed ones. */
    items: data,
    left: data?.filter((item) => !isRemoved(item)) ?? [],
    error,
    reload,
    changeError,
    /** What the rows need. */
    rows: {
      busy,
      isRemoved,
      onRemove: (item: T) =>
        void run(async () => {
          await remove(itemPath(item.id));
          setRemoved([...removed, item.id]);
        }),
      onUndo: (item: T) =>
        void run(async () => {
          await post<null>(apiPaths.undo, item);
          setRemoved(removed.filter((id) => id !== item.id));
        }),
    },
  };
};

export type RemovableRows<T extends { id: number }> = ReturnType<typeof useRemovable<T>>['rows'];
