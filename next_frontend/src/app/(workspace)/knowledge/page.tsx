// "use client";

// import { useMemo, useRef, useState } from "react";
// import {
//   ArrowRight,
//   Boxes,
//   FileText,
//   Globe,
//   Inbox,
//   Layers,
//   Link2,
//   MoreHorizontal,
//   RotateCw,
//   Scissors,
//   Search,
//   Trash2,
//   UploadCloud,
// } from "lucide-react";
// import { toast } from "sonner";

// import { documents as seed, type DocStatus } from "@/lib/mock-data";
// import {
//   EmptyState,
//   PageHeader,
//   Panel,
//   Pill,
//   PrototypeNote,
//   type Tone,
// } from "@/components/primitives";
// import { Button } from "@/components/ui/button";
// import { Progress } from "@/components/ui/progress";
// import {
//   Dialog,
//   DialogContent,
//   DialogDescription,
//   DialogFooter,
//   DialogHeader,
//   DialogTitle,
//   DialogTrigger,
// } from "@/components/ui/dialog";
// import {
//   DropdownMenu,
//   DropdownMenuContent,
//   DropdownMenuItem,
//   DropdownMenuTrigger,
// } from "@/components/ui/dropdown-menu";
// import { Input } from "@/components/ui/input";
// import {
//   Sheet,
//   SheetContent,
//   SheetHeader,
//   SheetTitle,
//   SheetDescription,
// } from "@/components/ui/sheet";

// const statusTone: Record<DocStatus, Tone> = {
//   Queued: "neutral",
//   Processing: "info",
//   Indexed: "success",
//   Failed: "danger",
// };

// const pipeline = [
//   { label: "Extract content", description: "Read document content", icon: FileText },
//   { label: "Chunk text", description: "Split into useful passages", icon: Scissors },
//   { label: "Generate embeddings", description: "Create semantic vectors", icon: Boxes },
//   { label: "Index for retrieval", description: "Make content searchable", icon: Layers },
// ];

// export default function KnowledgePage() {
//   const [docs, setDocs] = useState(seed);
//   const [query, setQuery] = useState("");
//   const [dragging, setDragging] = useState(false);
//   const [url, setUrl] = useState("");
//   const [selected, setSelected] = useState<(typeof seed)[number] | null>(null);
//   const fileRef = useRef<HTMLInputElement>(null);

//   const rows = useMemo(
//     () =>
//       docs.filter((document) =>
//         document.name.toLowerCase().includes(query.toLowerCase()),
//       ),
//     [docs, query],
//   );

//   const indexedCount = docs.filter((document) => document.status === "Indexed").length;
//   const failedCount = docs.filter((document) => document.status === "Failed").length;
//   const queuedCount = docs.filter(
//     (document) => document.status === "Queued" || document.status === "Processing",
//   ).length;

//   function addFiles(files: FileList | null) {
//     if (!files?.length) return;

//     const added = Array.from(files).map((file, index) => ({
//       id: `n${Date.now()}${index}`,
//       name: file.name,
//       type: file.name.split(".").pop()?.toUpperCase() ?? "File",
//       uploaded: "Just now",
//       status: "Queued" as DocStatus,
//       progress: 0,
//     }));

//     setDocs((current) => [...added, ...current]);
//     toast("Added to queue (demo)", {
//       description: "Files are not uploaded anywhere in this prototype.",
//     });

//     if (fileRef.current) fileRef.current.value = "";
//   }

//   function addUrl() {
//     const normalizedUrl = url.trim();

//     if (!/^https?:\/\/.+\..+/.test(normalizedUrl)) return;

//     setDocs((current) => [
//       {
//         id: `u${Date.now()}`,
//         name: normalizedUrl.replace(/^https?:\/\//, ""),
//         type: "Help-center URL",
//         uploaded: "Just now",
//         status: "Queued",
//         progress: 0,
//       },
//       ...current,
//     ]);

//     setUrl("");
//     toast("URL queued (demo)", {
//       description: "The source has only been added to this prototype.",
//     });
//   }

//   return (
//     <div className="mx-auto w-full max-w-[1600px] space-y-6">
//       <PageHeader
//         title="Knowledge Base"
//         description="Manage the company documentation used to retrieve relevant evidence for support-ticket resolution."
//         actions={
//           <div className="flex flex-wrap items-center gap-2">
//             <Dialog>
//               <DialogTrigger asChild>
//                 <Button variant="outline">
//                   <Link2 className="mr-2 h-4 w-4" />
//                   Connect URL
//                 </Button>
//               </DialogTrigger>
//               <DialogContent>
//                 <DialogHeader>
//                   <DialogTitle>Connect a help-center URL</DialogTitle>
//                   <DialogDescription>
//                     Add a public help-center source to the knowledge base.
//                     Actual crawling and indexing require backend integration.
//                   </DialogDescription>
//                 </DialogHeader>

//                 <Input
//                   placeholder="https://help.example.com"
//                   value={url}
//                   onChange={(event) => setUrl(event.target.value)}
//                   aria-label="Help-center URL"
//                 />

//                 <DialogFooter>
//                   <Button
//                     disabled={!/^https?:\/\/.+\..+/.test(url.trim())}
//                     onClick={addUrl}
//                   >
//                     Add source
//                   </Button>
//                 </DialogFooter>
//               </DialogContent>
//             </Dialog>

//             <Button onClick={() => fileRef.current?.click()}>
//               <UploadCloud className="mr-2 h-4 w-4" />
//               Upload documents
//             </Button>

//             <input
//               ref={fileRef}
//               type="file"
//               multiple
//               hidden
//               onChange={(event) => addFiles(event.target.files)}
//             />
//           </div>
//         }
//       />

//       <div className="grid gap-3 sm:grid-cols-3">
//         <div className="rounded-xl border bg-card p-4">
//           <p className="text-sm text-muted-foreground">Total sources</p>
//           <p className="mt-2 text-2xl font-semibold tracking-tight">
//             {docs.length}
//           </p>
//           <p className="mt-1 text-xs text-muted-foreground">
//             Documents and help-center sources
//           </p>
//         </div>
//         <div className="rounded-xl border bg-card p-4">
//           <p className="text-sm text-muted-foreground">Indexed sources</p>
//           <p className="mt-2 text-2xl font-semibold tracking-tight">
//             {indexedCount}
//           </p>
//           <p className="mt-1 text-xs text-muted-foreground">
//             Ready for retrieval
//           </p>
//         </div>
//         <div className="rounded-xl border bg-card p-4">
//           <p className="text-sm text-muted-foreground">Needs attention</p>
//           <p className="mt-2 text-2xl font-semibold tracking-tight">
//             {failedCount + queuedCount}
//           </p>
//           <p className="mt-1 text-xs text-muted-foreground">
//             {failedCount} failed · {queuedCount} queued or processing
//           </p>
//         </div>
//       </div>

//       <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
//         <Panel
//           title="Document ingestion"
//           description="How a source becomes searchable knowledge."
//           className="lg:col-span-2"
//         >
//           <ol className="grid grid-cols-2 gap-3 md:grid-cols-4">
//             {pipeline.map((step, index) => (
//               <li
//                 key={step.label}
//                 className="relative rounded-xl border bg-muted/20 p-3"
//               >
//                 <div className="grid h-9 w-9 place-items-center rounded-lg border bg-background text-primary">
//                   <step.icon className="h-4 w-4" />
//                 </div>
//                 <p className="mt-3 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
//                   Step {index + 1}
//                 </p>
//                 <p className="mt-1 text-sm font-semibold">{step.label}</p>
//                 <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
//                   {step.description}
//                 </p>
//                 {index < pipeline.length - 1 && (
//                   <ArrowRight className="absolute -right-2.5 top-1/2 z-10 hidden h-4 w-4 -translate-y-1/2 rounded-full bg-background text-muted-foreground md:block" />
//                 )}
//               </li>
//             ))}
//           </ol>
//         </Panel>

//         <Panel title="Ticket data stays separate">
//           <div className="flex items-start gap-3">
//             <div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
//               <Inbox className="h-4 w-4" />
//             </div>
//             <div>
//               <p className="text-sm font-medium">
//                 Operational records are not knowledge sources.
//               </p>
//               <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
//                 Incoming support tickets remain operational records. They are
//                 not added to the knowledge index. The knowledge base contains
//                 company documentation used to support ticket resolution.
//               </p>
//             </div>
//           </div>
//         </Panel>
//       </div>

//       <div
//         onDragOver={(event) => {
//           event.preventDefault();
//           setDragging(true);
//         }}
//         onDragLeave={(event) => {
//           event.preventDefault();
//           setDragging(false);
//         }}
//         onDrop={(event) => {
//           event.preventDefault();
//           setDragging(false);
//           addFiles(event.dataTransfer.files);
//         }}
//         className={`group flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-9 text-center transition-colors ${
//           dragging
//             ? "border-primary bg-primary/5"
//             : "border-border bg-card hover:border-primary/50 hover:bg-muted/20"
//         }`}
//         onClick={() => fileRef.current?.click()}
//       >
//         <div className="grid h-11 w-11 place-items-center rounded-xl border bg-background text-primary shadow-sm transition-transform group-hover:-translate-y-0.5">
//           <UploadCloud className="h-5 w-5" />
//         </div>
//         <p className="mt-3 text-sm font-semibold">
//           {dragging ? "Drop your documents here" : "Drag and drop documents"}
//         </p>
//         <p className="mt-1 text-xs text-muted-foreground">
//           Or click to browse files. Supported formats depend on backend
//           configuration.
//         </p>
//       </div>

//       <Panel
//         title="Knowledge sources"
//         description={`${indexedCount} of ${docs.length} sources are indexed and ready for retrieval.`}
//         action={
//           <div className="relative w-full sm:w-64">
//             <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
//             <Input
//               value={query}
//               onChange={(event) => setQuery(event.target.value)}
//               placeholder="Search sources..."
//               aria-label="Search sources"
//               className="h-9 pl-9"
//             />
//           </div>
//         }
//       >
//         {rows.length === 0 ? (
//           <EmptyState
//             title="No sources found"
//             description="Try another search or add a document to your knowledge base."
//           />
//         ) : (
//           <div className="overflow-x-auto">
//             <table className="w-full min-w-[720px] text-sm">
//               <thead>
//                 <tr className="border-b bg-muted/30 text-left text-xs text-muted-foreground">
//                   <th className="px-4 py-3 font-medium">Source</th>
//                   <th className="px-4 py-3 font-medium">Type</th>
//                   <th className="px-4 py-3 font-medium">Added</th>
//                   <th className="px-4 py-3 font-medium">Status</th>
//                   <th className="px-4 py-3 text-right font-medium">Actions</th>
//                 </tr>
//               </thead>
//               <tbody className="divide-y">
//                 {rows.map((document) => (
//                   <tr
//                     key={document.id}
//                     className="group transition-colors hover:bg-muted/20"
//                   >
//                     <td className="px-4 py-3.5">
//                       <button
//                         className="flex max-w-[360px] items-center gap-2.5 text-left font-medium transition-colors hover:text-primary"
//                         onClick={() => setSelected(document)}
//                       >
//                         <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border bg-background text-muted-foreground">
//                           {document.type === "Help-center URL" ? (
//                             <Globe className="h-4 w-4" />
//                           ) : (
//                             <FileText className="h-4 w-4" />
//                           )}
//                         </span>
//                         <span className="truncate">{document.name}</span>
//                       </button>
//                       {document.error && (
//                         <p className="ml-10 mt-1 max-w-md text-xs text-destructive">
//                           {document.error}
//                         </p>
//                       )}
//                     </td>
//                     <td className="px-4 py-3.5 text-muted-foreground">
//                       {document.type}
//                     </td>
//                     <td className="px-4 py-3.5 text-muted-foreground">
//                       {document.uploaded}
//                     </td>
//                     <td className="px-4 py-3.5">
//                       <div className="flex flex-col items-start gap-2">
//                         <Pill tone={statusTone[document.status]}>
//                           {document.status}
//                         </Pill>
//                         {document.status === "Processing" && (
//                           <Progress
//                             value={document.progress}
//                             className="h-1.5 w-28"
//                             aria-label="Ingestion progress"
//                           />
//                         )}
//                       </div>
//                     </td>
//                     <td className="px-4 py-3.5 text-right">
//                       <div className="flex justify-end gap-1">
//                         {document.status === "Failed" && (
//                           <Button
//                             size="sm"
//                             variant="outline"
//                             onClick={() => {
//                               setDocs((current) =>
//                                 current.map((item) =>
//                                   item.id === document.id
//                                     ? {
//                                         ...item,
//                                         status: "Queued" as DocStatus,
//                                         error: "",
//                                         progress: 0,
//                                       }
//                                     : item,
//                                 ),
//                               );
//                               toast("Retry queued (demo)");
//                             }}
//                           >
//                             <RotateCw className="mr-1.5 h-3.5 w-3.5" />
//                             Retry
//                           </Button>
//                         )}

//                         <DropdownMenu>
//                           <DropdownMenuTrigger asChild>
//                             <Button
//                               size="icon"
//                               variant="ghost"
//                               className="h-8 w-8"
//                               aria-label="More source actions"
//                             >
//                               <MoreHorizontal className="h-4 w-4" />
//                             </Button>
//                           </DropdownMenuTrigger>
//                           <DropdownMenuContent align="end">
//                             <DropdownMenuItem
//                               onClick={() => setSelected(document)}
//                             >
//                               View details
//                             </DropdownMenuItem>
//                             <DropdownMenuItem
//                               onClick={() =>
//                                 toast("Re-index requested (demo)")
//                               }
//                             >
//                               <RotateCw className="mr-2 h-4 w-4" />
//                               Re-index
//                             </DropdownMenuItem>
//                             <DropdownMenuItem
//                               className="text-destructive focus:text-destructive"
//                               onClick={() => {
//                                 setDocs((current) =>
//                                   current.filter(
//                                     (item) => item.id !== document.id,
//                                   ),
//                                 );
//                                 if (selected?.id === document.id) {
//                                   setSelected(null);
//                                 }
//                                 toast("Source removed from this demo");
//                               }}
//                             >
//                               <Trash2 className="mr-2 h-4 w-4" />
//                               Remove source
//                             </DropdownMenuItem>
//                           </DropdownMenuContent>
//                         </DropdownMenu>
//                       </div>
//                     </td>
//                   </tr>
//                 ))}
//               </tbody>
//             </table>
//           </div>
//         )}
//       </Panel>

//       <PrototypeNote>
//         Uploads, retries, re-indexing, and removals currently update the
//         on-screen prototype only. They are not persisted or sent to a backend.
//       </PrototypeNote>

//       <Sheet
//         open={!!selected}
//         onOpenChange={(open) => !open && setSelected(null)}
//       >
//         <SheetContent className="w-full overflow-y-auto sm:max-w-md">
//           {selected && (
//             <>
//               <SheetHeader>
//                 <SheetTitle className="break-all pr-6">
//                   {selected.name}
//                 </SheetTitle>
//                 <SheetDescription>
//                   {selected.type} · Added {selected.uploaded}
//                 </SheetDescription>
//               </SheetHeader>

//               <div className="space-y-5 px-4">
//                 <div className="rounded-xl border bg-muted/20 p-4">
//                   <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
//                     Ingestion status
//                   </p>
//                   <div className="mt-2 flex items-center justify-between">
//                     <Pill tone={statusTone[selected.status]}>
//                       {selected.status}
//                     </Pill>
//                     <span className="text-xs text-muted-foreground">
//                       {selected.progress ?? 0}% complete
//                     </span>
//                   </div>
//                   {selected.status === "Processing" && (
//                     <Progress
//                       value={selected.progress}
//                       className="mt-3 h-1.5"
//                     />
//                   )}
//                 </div>

//                 <div className="space-y-3 text-sm">
//                   <div className="flex justify-between gap-3">
//                     <span className="text-muted-foreground">Source type</span>
//                     <span className="font-medium">{selected.type}</span>
//                   </div>
//                   <div className="flex justify-between gap-3">
//                     <span className="text-muted-foreground">Added</span>
//                     <span className="font-medium">{selected.uploaded}</span>
//                   </div>
//                   <div className="flex justify-between gap-3">
//                     <span className="text-muted-foreground">Chunks indexed</span>
//                     <span className="font-medium">
//                       {selected.chunks ?? "—"}
//                     </span>
//                   </div>
//                   <div className="flex justify-between gap-3">
//                     <span className="text-muted-foreground">Used for</span>
//                     <span className="text-right font-medium">
//                       Ticket resolution
//                     </span>
//                   </div>
//                 </div>

//                 {selected.error && (
//                   <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-xs text-destructive">
//                     {selected.error}
//                   </div>
//                 )}
//               </div>
//             </>
//           )}
//         </SheetContent>
//       </Sheet>
//     </div>
//   );
// }

import { KnowledgeSources } from "@/components/knowledge/knowledge-sources";

export default function KnowledgePage() {
  return <KnowledgeSources mode="knowledge" />;
}
