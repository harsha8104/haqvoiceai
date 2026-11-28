import "@fontsource-variable/manrope";
import "@fontsource/noto-sans-telugu/telugu-400.css";
import "@fontsource/noto-sans-telugu/telugu-700.css";
import "@fontsource/noto-sans-devanagari/devanagari-400.css";
import "@fontsource/noto-sans-devanagari/devanagari-700.css";
import "./styles.css";

export const metadata = {
  title: "HaqVoice AI | Know your rights",
  description: "Speak in your language to find help with workplace rights, welfare schemes and complaints.",
};

export default function Layout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
