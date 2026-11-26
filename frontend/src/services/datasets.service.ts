import { api, params } from "./api";
import type {
  AdminStatus,
  AuditLogEntry,
  Dataset,
  DatasetAdmin,
  IngestionJob,
  Page,
  RejectedRecord,
  Role,
  User,
} from "../types/api";

export const datasetsService = {
  list: async () => (await api.get<Dataset[]>("/datasets")).data,
  adminList: async () => (await api.get<DatasetAdmin[]>("/admin/datasets")).data,
  jobs: async (q: { dataset_id?: number; status?: string; limit?: number; offset?: number } = {}) =>
    (await api.get<Page<IngestionJob>>("/ingestion-jobs", { params: params(q) })).data,
  rejected: async (jobId: number) => (await api.get<Page<RejectedRecord>>(`/ingestion-jobs/${jobId}/rejected`)).data,
  sync: async (id: number, force = false) =>
    (await api.post<{ detail: string }>(`/datasets/${id}/sync`, { force })).data,
  importFile: async (id: number, file: File, force = false) => {
    const form = new FormData();
    form.append("file", file);
    return (await api.post<IngestionJob>(`/datasets/${id}/import`, form, { params: { force } })).data;
  },
  update: async (id: number, body: Partial<Pick<DatasetAdmin, "is_enabled" | "refresh_interval_minutes">>) =>
    (await api.patch<DatasetAdmin>(`/admin/datasets/${id}`, body)).data,
  adminStatus: async () => (await api.get<AdminStatus>("/admin/status")).data,
};

export const adminService = {
  users: async () => (await api.get<User[]>("/admin/users")).data,
  createUser: async (body: { name: string; email: string; password: string; role: Role }) =>
    (await api.post<User>("/admin/users", body)).data,
  updateUser: async (id: number, body: Partial<{ role: Role; is_active: boolean }>) =>
    (await api.patch<User>(`/admin/users/${id}`, body)).data,
  auditLogs: async (limit = 50) => (await api.get<Page<AuditLogEntry>>("/admin/audit-logs", { params: { limit } })).data,
};
