import type {
  AuthResponse,
  Cart,
  ChatResponse,
  DietaryPreference,
  Menu,
  Order,
  OrderListResponse,
  Profile,
  RestaurantSearchResponse,
} from "@/lib/types";

const API_BASE = (process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const TOKEN_KEY = "twiggy.access_token";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function readToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  if (typeof window !== "undefined") window.sessionStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}, token = readToken()): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers, cache: "no-store" });
  } catch {
    throw new ApiError("Couldn't connect to Twiggy Genie. Check that the backend is running and try again.", 0);
  }

  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new Event("twiggy:unauthorized"));
    }
    const detail = typeof body?.detail === "string" ? body.detail : undefined;
    const defaults: Record<number, string> = {
      401: "Your session has expired. Please sign in again.",
      403: "You don't have permission to do that.",
      404: "That item could not be found.",
      500: "Twiggy Genie is having trouble. Please try again.",
    };
    throw new ApiError(detail || defaults[response.status] || "Something went wrong. Please try again.", response.status);
  }
  return body as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }, null),
  signup: (input: {
    name: string;
    email: string;
    password: string;
    city: string;
    delivery_address: string;
    dietary_preference: DietaryPreference;
    allergens: string[];
    default_budget_inr: number | null;
  }) =>
    request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(input),
    }, null),
  profile: () => request<Profile>("/api/auth/profile"),
  updateProfile: (input: Partial<Pick<Profile, "name" | "city" | "delivery_address" | "dietary_preference" | "allergens" | "default_budget_inr">>) =>
    request<Profile>("/api/auth/profile", { method: "PATCH", body: JSON.stringify(input) }),
  searchRestaurants: (city?: string) => {
    const query = new URLSearchParams({ page_size: "8" });
    if (city?.trim()) query.set("city", city.trim());
    return request<RestaurantSearchResponse>(`/api/restaurants?${query.toString()}`);
  },
  menu: (restaurantId: string, dietary?: DietaryPreference) => {
    const query = dietary ? `?dietary_classification=${encodeURIComponent(dietary)}` : "";
    return request<Menu>(`/api/restaurants/${encodeURIComponent(restaurantId)}/menu${query}`);
  },
  cart: () => request<Cart>("/api/cart"),
  addCartItem: (dishId: string, quantity: number) =>
    request<Cart>("/api/cart/items", { method: "POST", body: JSON.stringify({ dish_id: dishId, quantity }) }),
  updateCartItem: (itemId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),
  removeCartItem: (itemId: string) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(itemId)}`, { method: "DELETE" }),
  clearCart: () => request<Cart>("/api/cart", { method: "DELETE" }),
  chat: (message: string, conversationId?: string) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, ...(conversationId ? { conversation_id: conversationId } : {}) }),
    }),
  orders: () => request<OrderListResponse>("/api/orders"),
  order: (orderId: string) => request<Order>(`/api/orders/${encodeURIComponent(orderId)}`),
  simulateNextOrderStatus: (orderId: string) =>
    request<Order>(`/api/orders/${encodeURIComponent(orderId)}/simulate-next`, { method: "POST" }),
  cancelOrder: (orderId: string) =>
    request<Order>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, { method: "POST" }),
};
