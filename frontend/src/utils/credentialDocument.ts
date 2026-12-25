/**
 * OraVisionAI — Dentist credential document helpers. The server repeats these checks.
 */

export const DOCUMENT_TYPES = [
  'Dental Council Registration',
  'State Dental Board License',
  'Specialist Board Certification',
  'Professional Indemnity Certificate',
  'Hospital Privileges Credential',
];

export const ACCEPTED_DOCUMENTS = '.pdf,.doc,.docx';
const MAX_BYTES = 10 * 1024 * 1024;

export function checkDocument(file: File): string | null {
  if (!/\.(pdf|docx?)$/i.test(file.name)) return 'Attach a PDF or Word document (.pdf, .doc or .docx).';
  if (file.size === 0) return 'The attached file is empty.';
  if (file.size > MAX_BYTES) return 'The document is larger than 10 MB.';
  return null;
}

export const isWebLink = (value: string) => /^https?:\/\/[^\s/]+/i.test(value.trim());

export const isStoredDocument = (url: string) => url.startsWith('storage:');

export const fileSize = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

export function saveBlob(blob: Blob, fileName: string): void {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
}
