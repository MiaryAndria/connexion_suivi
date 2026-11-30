import { QueryClientProvider } from "@tanstack/react-query";

import { ToastProvider } from "../components/ui/Toast";
import { AuthProvider } from "../hooks/useAuth";
import { queryClient } from "../lib/queryClient";

export function Providers({ children }) {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>{children}</ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
