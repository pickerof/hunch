import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./style.css";

export const metadata = {
  title: "Hunch · Strategy studio",
  description: "Turn market ideas into paper trading strategies.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
