export type DietaryPreference = "veg" | "jain" | "eggetarian" | "nonveg";

export interface Profile {
  user_id: string;
  name: string;
  email: string;
  delivery_address: string | null;
  city: string | null;
  dietary_preference: DietaryPreference;
  allergens: string[];
  default_budget_inr: string | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: Profile;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string | null;
  rating: string;
  open_hours: string;
  price_band: number;
  is_open: boolean;
}

export interface RestaurantSearchResponse {
  total: number;
  page: number;
  page_size: number;
  restaurants: Restaurant[];
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  dietary_classification: DietaryPreference;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price_inr: string;
  preparation_time_minutes: number;
  rating: string;
}

export interface Menu {
  restaurant_id: string;
  restaurant_name: string;
  total: number;
  dishes: Dish[];
}

export interface CartItem {
  item_id: string;
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  quantity: number;
  unit_price_inr: string;
  subtotal_inr: string;
  dietary_classification: string;
  allergens: string[];
}

export interface Cart {
  cart_id: string | null;
  version: number;
  items: CartItem[];
  total_inr: string;
}

export interface OrderItem {
  dish_id: string;
  restaurant_id: string;
  dish_name: string;
  unit_price_inr: string;
  quantity: number;
  subtotal_inr: string;
  dietary_classification: string;
  allergens: string[];
}

export type OrderStatus =
  | "placed"
  | "accepted"
  | "preparing"
  | "ready"
  | "out_for_delivery"
  | "delivered"
  | "cancelled"
  | "draft";

export interface Order {
  id: string;
  status: OrderStatus;
  total_inr: string;
  estimated_delivery_minutes: number | null;
  delivery_address: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  status_history: Array<{ status: OrderStatus; note: string | null; created_at: string }>;
}

export interface OrderListResponse {
  orders: Order[];
}

export interface ToolEvent {
  tool_name: string;
  input_summary: Record<string, unknown>;
  status: "succeeded" | "failed" | "blocked";
  result_summary?: string | null;
  error_code?: string | null;
  error?: string | null;
}

export interface ChatResponse {
  conversation_id: string;
  response: string;
  tool_events: ToolEvent[];
}
