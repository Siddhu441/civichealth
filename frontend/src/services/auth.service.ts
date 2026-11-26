import { api, tokenStore } from "./api";
import type { TokenResponse, User } from "../types/api";

export const authService = {
  async login(email: string, password: string): Promise<User> {
    const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
    tokenStore.set(data.access_token);
    return data.user;
  },
  async me(): Promise<User> {
    const { data } = await api.get<User>("/auth/me");
    return data;
  },
  logout() {
    tokenStore.set(null);
  },
  hasToken(): boolean {
    return !!tokenStore.get();
  },
};
