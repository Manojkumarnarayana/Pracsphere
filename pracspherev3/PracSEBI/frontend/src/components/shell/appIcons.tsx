import {
    AccountBookOutlined,
    AppstoreOutlined,
    AuditOutlined,
    BankOutlined,
    BookOutlined,
    CalculatorOutlined,
    CloudServerOutlined,
    CustomerServiceOutlined,
    DollarOutlined,
    FileProtectOutlined,
    FileTextOutlined,
    FolderOutlined,
    GlobalOutlined,
    HomeOutlined,
    IdcardOutlined,
    LockOutlined,
    RobotOutlined,
    SafetyOutlined,
    ScheduleOutlined,
    ShopOutlined,
    SolutionOutlined,
    TeamOutlined,
} from "@ant-design/icons";
import type { ReactNode } from "react";

import type { Tone } from "../../app/theme";

/** Manifest `icon` names (PLATFORM-CONTRACTS.md, contract 3) to icons. Unknown names fall back to the app grid icon. */
const ICONS: Record<string, ReactNode> = {
    appstore: <AppstoreOutlined />,
    audit: <AuditOutlined />,
    bank: <BankOutlined />,
    book: <BookOutlined />,
    calculator: <CalculatorOutlined />,
    "cloud-server": <CloudServerOutlined />,
    "customer-service": <CustomerServiceOutlined />,
    dollar: <DollarOutlined />,
    "file-protect": <FileProtectOutlined />,
    "file-text": <FileTextOutlined />,
    folder: <FolderOutlined />,
    global: <GlobalOutlined />,
    home: <HomeOutlined />,
    idcard: <IdcardOutlined />,
    lock: <LockOutlined />,
    receipt: <AccountBookOutlined />,
    robot: <RobotOutlined />,
    safety: <SafetyOutlined />,
    scale: <SolutionOutlined />,
    schedule: <ScheduleOutlined />,
    shop: <ShopOutlined />,
    team: <TeamOutlined />,
};

export function appIcon(icon?: string): ReactNode {
    if (icon && /^(https?:)?\//.test(icon)) return <img src={icon} alt="" />;
    return ICONS[(icon ?? "").toLowerCase()] ?? <AppstoreOutlined />;
}

/** A stable tone per app so each tile keeps its colour everywhere. Red and slate are left for status. */
const TONES: Tone[] = ["blue", "teal", "purple", "orange", "green"];

export function appTone(appKey: string): Tone {
    let h = 0;
    for (const ch of appKey) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    return TONES[h % TONES.length];
}
