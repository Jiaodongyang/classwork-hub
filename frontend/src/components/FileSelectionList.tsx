import { useEffect, useState } from "react";

import { formatFileSize } from "../utils/format";
import { isImageFile } from "../utils/files";

interface FileSelectionListProps {
  files: File[];
  onRemove: (index: number) => void;
}

export function FileSelectionList({
  files,
  onRemove,
}: FileSelectionListProps) {
  const [previewUrls, setPreviewUrls] = useState<(string | null)[]>([]);

  useEffect(() => {
    const urls = files.map((file) =>
      isImageFile(file) ? URL.createObjectURL(file) : null,
    );
    setPreviewUrls(urls);
    return () => {
      urls.forEach((url) => {
        if (url) {
          URL.revokeObjectURL(url);
        }
      });
    };
  }, [files]);

  if (files.length === 0) {
    return null;
  }

  return (
    <ul className="selected-file-list" aria-label="已选择的文件">
      {files.map((file, index) => (
        <li className="selected-file-item" key={`${file.name}-${file.lastModified}-${index}`}>
          {previewUrls[index] ? (
            <img src={previewUrls[index] ?? ""} alt="" />
          ) : (
            <span className="file-type-badge">
              {file.name.toLowerCase().endsWith(".pdf") ? "PDF" : "文件"}
            </span>
          )}
          <div className="selected-file-copy">
            <strong>{file.name}</strong>
            <small>{formatFileSize(file.size)}</small>
          </div>
          <button
            className="text-button danger-text-button"
            type="button"
            onClick={() => onRemove(index)}
          >
            删除
          </button>
        </li>
      ))}
    </ul>
  );
}
