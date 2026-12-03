export const MAX_IMAGE_FILE_BYTES = 2 * 1024 * 1024;
export const MAX_NON_IMAGE_FILE_BYTES = 20 * 1024 * 1024;
export const MAX_SUBMISSION_IMAGES = 9;
export const MAX_ASSIGNMENT_FILES = 9;

const IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp", ".gif"];

function extensionOf(file: File): string {
  const dot = file.name.lastIndexOf(".");
  return dot === -1 ? "" : file.name.slice(dot).toLowerCase();
}

export function isImageFile(file: File): boolean {
  return file.type.startsWith("image/") || IMAGE_EXTENSIONS.includes(extensionOf(file));
}

function formatLimit(bytes: number): string {
  return `${bytes / 1024 / 1024} MB`;
}

export function validateAssignmentFiles(files: File[]): string {
  if (files.length > MAX_ASSIGNMENT_FILES) {
    return `作业附件最多 ${MAX_ASSIGNMENT_FILES} 个，请删除多余文件后再发布`;
  }
  const oversized = files.find((file) => {
    const limit = isImageFile(file)
      ? MAX_IMAGE_FILE_BYTES
      : MAX_NON_IMAGE_FILE_BYTES;
    return file.size > limit;
  });
  if (oversized) {
    const limit = isImageFile(oversized)
      ? MAX_IMAGE_FILE_BYTES
      : MAX_NON_IMAGE_FILE_BYTES;
    return `“${oversized.name}”超过 ${formatLimit(limit)} 限制`;
  }
  return "";
}

export function validateSubmissionImages(files: File[]): string {
  if (files.length > MAX_SUBMISSION_IMAGES) {
    return `每次最多上传 ${MAX_SUBMISSION_IMAGES} 张图片，请删除多余图片后再提交`;
  }
  const nonImage = files.find((file) => !isImageFile(file));
  if (nonImage) {
    return `“${nonImage.name}”不是支持的图片格式`;
  }
  const oversized = files.find((file) => file.size > MAX_IMAGE_FILE_BYTES);
  if (oversized) {
    return `“${oversized.name}”超过 2 MB 限制，请压缩后再上传`;
  }
  return "";
}

export function validatePaperFile(file: File | null): string {
  if (!file) {
    return "";
  }
  const extension = extensionOf(file);
  if (isImageFile(file)) {
    return file.size > MAX_IMAGE_FILE_BYTES
      ? `图片“${file.name}”超过 2 MB 限制，请压缩后再上传`
      : "";
  }
  if (extension === ".pdf" || file.type === "application/pdf") {
    return file.size > MAX_NON_IMAGE_FILE_BYTES
      ? `PDF“${file.name}”超过 20 MB 限制`
      : "";
  }
  return "试卷仅支持 PDF、JPG、PNG、WEBP 或 GIF 文件";
}
