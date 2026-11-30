import { createApp } from "vue";
import * as frame from "@hanafubuki/extension-sdk/frame";
import { frameUi } from "@hanafubuki/extension-sdk/ui";
import { currentPage, viewFor } from "./pages";
import "./style.css";

createApp(viewFor(currentPage())).use(frameUi(frame)).mount("#app");
