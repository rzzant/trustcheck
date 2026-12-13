import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import {
  ensureGuestSession,
  fetchCheckHistory,
  submitTextCheck,
  upgradeGuestAccount,
} from "../src/api/client";
import type {
  CheckResultResponse,
  LanguageCode,
  UserOut,
  Verdict,
} from "../src/types/api";

const VERDICT_META: Record<
  Verdict,
  { label: string; badgeBg: string; badgeText: string; icon: string }
> = {
  HIGH_RISK: {
    label: "High Risk",
    badgeBg: "#FDECEC",
    badgeText: "#B42318",
    icon: "!",
  },
  LOOKS_SUSPICIOUS: {
    label: "Looks Suspicious",
    badgeBg: "#FEF3C7",
    badgeText: "#B45309",
    icon: "?",
  },
  NO_OBVIOUS_RED_FLAGS: {
    label: "No Obvious Red Flags",
    badgeBg: "#E8F5EE",
    badgeText: "#166534",
    icon: "i",
  },
  UNABLE_TO_DETERMINE: {
    label: "Unable to Determine",
    badgeBg: "#EEF2F6",
    badgeText: "#475467",
    icon: "-",
  },
};

const SAMPLE_KYC_SCAM =
  "Dear SBI Customer, your YONO account will be blocked today because your PAN KYC has expired. Update immediately at https://sbi-kyc-update-alert.xyz or call +919876543210.";

export default function HomeScreen() {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<UserOut | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [text, setText] = useState("");
  const [latestResult, setLatestResult] = useState<CheckResultResponse | null>(
    null
  );
  const [showUpgrade, setShowUpgrade] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useEffect(() => {
    ensureGuestSession("en")
      .then((u) => {
        setUser(u);
        setBootError(null);
      })
      .catch((err: unknown) => {
        setBootError(err instanceof Error ? err.message : "Failed to initialize session");
      });
  }, []);

  const historyQuery = useQuery({
    queryKey: ["check-history", user?.id],
    queryFn: fetchCheckHistory,
    enabled: Boolean(user),
  });

  const checkMutation = useMutation({
    mutationFn: () => submitTextCheck({ text, language }),
    onSuccess: (result) => {
      setLatestResult(result);
      void queryClient.invalidateQueries({ queryKey: ["check-history"] });
    },
  });

  const upgradeMutation = useMutation({
    mutationFn: () => upgradeGuestAccount({ email, password, language }),
    onSuccess: (updatedUser) => {
      setUser(updatedUser);
      setShowUpgrade(false);
      setPassword("");
      void queryClient.invalidateQueries({ queryKey: ["check-history"] });
    },
  });

  const verdictStyle = latestResult
    ? VERDICT_META[latestResult.verdict]
    : null;

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView
        contentContainerStyle={styles.container}
        keyboardShouldPersistTaps="handled"
      >
        <View style={styles.header}>
          <View>
            <Text style={styles.brand}>TrustCheck</Text>
            <Text style={styles.subtitle}>
              {user
                ? user.is_guest
                  ? "Guest session"
                  : user.email
                : "Connecting..."}
            </Text>
          </View>
          <View style={styles.langRow}>
            {(["en", "hi", "hinglish"] as const).map((code) => (
              <Pressable
                key={code}
                onPress={() => setLanguage(code)}
                style={[
                  styles.langPill,
                  language === code && styles.langPillActive,
                ]}
              >
                <Text
                  style={[
                    styles.langText,
                    language === code && styles.langTextActive,
                  ]}
                >
                  {code.toUpperCase()}
                </Text>
              </Pressable>
            ))}
          </View>
        </View>

        {bootError ? (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{bootError}</Text>
          </View>
        ) : null}

        <View style={styles.card}>
          <Text style={styles.heroTitle}>
            Something suspicious? Check before you trust.
          </Text>
          <TextInput
            value={text}
            onChangeText={setText}
            placeholder="Paste SMS, WhatsApp message, KYC alert, or job offer..."
            placeholderTextColor="#98A2B3"
            multiline
            maxLength={5000}
            style={styles.input}
            textAlignVertical="top"
          />
          <View style={styles.actionRow}>
            <Pressable
              onPress={() => setText(SAMPLE_KYC_SCAM)}
              style={styles.secondaryBtn}
            >
              <Text style={styles.secondaryBtnText}>Try sample KYC scam</Text>
            </Pressable>
            <Pressable
              onPress={() => checkMutation.mutate()}
              disabled={checkMutation.isPending || text.trim().length === 0}
              style={[
                styles.primaryBtn,
                (checkMutation.isPending || text.trim().length === 0) &&
                  styles.btnDisabled,
              ]}
            >
              {checkMutation.isPending ? (
                <ActivityIndicator color="#FFFFFF" />
              ) : (
                <Text style={styles.primaryBtnText}>Check message</Text>
              )}
            </Pressable>
          </View>
          {checkMutation.isError ? (
            <Text style={styles.errorText}>
              {checkMutation.error instanceof Error
                ? checkMutation.error.message
                : "Check failed"}
            </Text>
          ) : null}
        </View>

        {latestResult && verdictStyle ? (
          <View style={styles.card}>
            <View
              style={[
                styles.verdictBadge,
                { backgroundColor: verdictStyle.badgeBg },
              ]}
            >
              <Text
                style={[
                  styles.verdictIcon,
                  { color: verdictStyle.badgeText },
                ]}
              >
                [{verdictStyle.icon}]
              </Text>
              <Text
                style={[
                  styles.verdictLabel,
                  { color: verdictStyle.badgeText },
                ]}
              >
                {verdictStyle.label}
              </Text>
            </View>

            <Text style={styles.resultHeadline}>{latestResult.headline}</Text>
            <Text style={styles.bodyText}>{latestResult.explanation}</Text>

            {latestResult.findings.length > 0 ? (
              <View style={styles.section}>
                <Text style={styles.sectionTitle}>Evidence Found</Text>
                {latestResult.findings.map((finding, idx) => (
                  <View key={`${finding.indicator}-${idx}`} style={styles.findingItem}>
                    <Text style={styles.findingMeta}>
                      {finding.severity.toUpperCase()} · {finding.category}
                    </Text>
                    <Text style={styles.findingExplain}>{finding.explanation}</Text>
                    <Text style={styles.findingEvidence}>
                      Matched: &ldquo;{finding.evidence_masked}&rdquo;
                    </Text>
                  </View>
                ))}
              </View>
            ) : null}

            <View style={styles.section}>
              <Text style={styles.sectionTitle}>What to do next</Text>
              {latestResult.next_steps.map((step, idx) => (
                <Text key={idx} style={styles.stepText}>
                  • {step}
                </Text>
              ))}
            </View>

            <Text style={styles.disclaimer}>{latestResult.disclaimer}</Text>
          </View>
        ) : null}

        {user?.is_guest ? (
          <View style={styles.card}>
            <Pressable onPress={() => setShowUpgrade((prev) => !prev)}>
              <Text style={styles.sectionTitle}>
                {showUpgrade
                  ? "Create account (keeps your guest history)"
                  : "Save your history with an account →"}
              </Text>
            </Pressable>
            {showUpgrade ? (
              <View style={styles.upgradeForm}>
                <TextInput
                  value={email}
                  onChangeText={setEmail}
                  placeholder="Email address"
                  autoCapitalize="none"
                  keyboardType="email-address"
                  style={styles.smallInput}
                />
                <TextInput
                  value={password}
                  onChangeText={setPassword}
                  placeholder="Password (min 8 chars + digit)"
                  secureTextEntry
                  style={styles.smallInput}
                />
                <Pressable
                  onPress={() => upgradeMutation.mutate()}
                  disabled={upgradeMutation.isPending}
                  style={styles.primaryBtn}
                >
                  <Text style={styles.primaryBtnText}>
                    {upgradeMutation.isPending ? "Saving..." : "Upgrade Guest Account"}
                  </Text>
                </Pressable>
                {upgradeMutation.isError ? (
                  <Text style={styles.errorText}>
                    {upgradeMutation.error instanceof Error
                      ? upgradeMutation.error.message
                      : "Upgrade failed"}
                  </Text>
                ) : null}
              </View>
            ) : null}
          </View>
        ) : null}

        {historyQuery.data && historyQuery.data.items.length > 0 ? (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Recent Checks</Text>
            {historyQuery.data.items.slice(0, 5).map((item) => (
              <View key={item.id} style={styles.historyRow}>
                <Text style={styles.historyVerdict}>{item.verdict ?? item.status}</Text>
                <Text style={styles.historyHeadline} numberOfLines={1}>
                  {item.headline ?? "Check completed"}
                </Text>
              </View>
            ))}
          </View>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: "#F7F8FA" },
  container: { padding: 16, gap: 14 },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  brand: { fontSize: 22, fontWeight: "700", color: "#101828" },
  subtitle: { fontSize: 12, color: "#667085", marginTop: 2 },
  langRow: { flexDirection: "row", gap: 6 },
  langPill: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 999,
    backgroundColor: "#EAECF0",
  },
  langPillActive: { backgroundColor: "#101828" },
  langText: { fontSize: 11, fontWeight: "600", color: "#344054" },
  langTextActive: { color: "#FFFFFF" },
  card: {
    backgroundColor: "#FFFFFF",
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: "#EAECF0",
    gap: 10,
  },
  heroTitle: { fontSize: 17, fontWeight: "600", color: "#101828" },
  input: {
    minHeight: 112,
    borderWidth: 1,
    borderColor: "#D0D5DD",
    borderRadius: 12,
    padding: 12,
    fontSize: 15,
    color: "#101828",
    backgroundColor: "#FCFCFD",
  },
  smallInput: {
    borderWidth: 1,
    borderColor: "#D0D5DD",
    borderRadius: 10,
    padding: 10,
    fontSize: 14,
    color: "#101828",
  },
  actionRow: { flexDirection: "row", gap: 8, justifyContent: "space-between" },
  primaryBtn: {
    flex: 1,
    minHeight: 46,
    borderRadius: 12,
    backgroundColor: "#111827",
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 14,
  },
  primaryBtnText: { color: "#FFFFFF", fontWeight: "600", fontSize: 14 },
  secondaryBtn: {
    minHeight: 46,
    borderRadius: 12,
    backgroundColor: "#F2F4F7",
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 12,
  },
  secondaryBtnText: { color: "#344054", fontWeight: "600", fontSize: 13 },
  btnDisabled: { opacity: 0.45 },
  verdictBadge: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 999,
  },
  verdictIcon: { fontWeight: "700", fontSize: 13 },
  verdictLabel: { fontWeight: "700", fontSize: 13 },
  resultHeadline: { fontSize: 16, fontWeight: "700", color: "#101828" },
  bodyText: { fontSize: 14, lineHeight: 20, color: "#344054" },
  section: { gap: 6, marginTop: 4 },
  sectionTitle: { fontSize: 14, fontWeight: "700", color: "#101828" },
  findingItem: {
    backgroundColor: "#F9FAFB",
    borderRadius: 10,
    padding: 10,
    borderWidth: 1,
    borderColor: "#EAECF0",
    gap: 4,
  },
  findingMeta: { fontSize: 11, fontWeight: "700", color: "#667085" },
  findingExplain: { fontSize: 13, color: "#101828", lineHeight: 18 },
  findingEvidence: { fontSize: 12, color: "#475467", fontStyle: "italic" },
  stepText: { fontSize: 13, color: "#1D2939", lineHeight: 19 },
  disclaimer: { fontSize: 12, color: "#667085", marginTop: 4 },
  upgradeForm: { gap: 8, marginTop: 4 },
  historyRow: {
    paddingVertical: 6,
    borderTopWidth: 1,
    borderTopColor: "#F2F4F7",
  },
  historyVerdict: { fontSize: 11, fontWeight: "700", color: "#344054" },
  historyHeadline: { fontSize: 13, color: "#475467" },
  errorBox: {
    backgroundColor: "#FDECEC",
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#FECDCA",
  },
  errorText: { color: "#B42318", fontSize: 13 },
});
