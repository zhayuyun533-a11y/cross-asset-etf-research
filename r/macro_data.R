# Optional retrospective monthly macro snapshots from official FRED observations.
# Sourcing performs no downloads, analysis or file writes.

macro_series_spec_r <- function() {
  list(
    CPIAUCSL=list(id="CPIAUCSL",title="Consumer Price Index for All Urban Consumers: All Items in U.S. City Average",
      source="U.S. Bureau of Labor Statistics",units="Index 1982-1984=100",seasonal_adjustment="Seasonally Adjusted",
      frequency="Monthly",source_url="https://fred.stlouisfed.org/series/CPIAUCSL",
      usage="Public Domain: Citation Requested",
      citation="U.S. Bureau of Labor Statistics, Consumer Price Index for All Urban Consumers: All Items in U.S. City Average [CPIAUCSL], retrieved from FRED, Federal Reserve Bank of St. Louis."),
    FEDFUNDS=list(id="FEDFUNDS",title="Federal Funds Effective Rate",
      source="Board of Governors of the Federal Reserve System (US)",units="Percent",seasonal_adjustment="Not Seasonally Adjusted",
      frequency="Monthly",source_url="https://fred.stlouisfed.org/series/FEDFUNDS",
      usage="Public Domain: Citation Requested",
      citation="Board of Governors of the Federal Reserve System (US), Federal Funds Effective Rate [FEDFUNDS], retrieved from FRED, Federal Reserve Bank of St. Louis."),
    USREC=list(id="USREC",title="NBER based Recession Indicators for the United States from the Period following the Peak through the Trough",
      source="Federal Reserve Bank of St. Louis; interpretation of NBER business-cycle dates",units="+1 or 0",seasonal_adjustment="Not Seasonally Adjusted",
      frequency="Monthly",source_url="https://fred.stlouisfed.org/series/USREC",
      usage="Copyrighted: Citation Required",
      citation="Federal Reserve Bank of St. Louis, NBER based Recession Indicators for the United States from the Period following the Peak through the Trough [USREC], retrieved from FRED, Federal Reserve Bank of St. Louis.")
  )
}

.macro_month_r <- function(value,label="month") {
  if (inherits(value,"Date")) value <- format(value,"%Y-%m")
  if (!is.character(value) || length(value)!=1L || is.na(value) ||
      !grepl("^[0-9]{4}-(0[1-9]|1[0-2])$",value) || substr(value,1,4)=="0000")
    stop(label," must be YYYY-MM",call.=FALSE)
  as.Date(paste0(value,"-01"))
}

.macro_range_r <- function(start,end) {
  start <- .macro_month_r(start,"start")
  end <- .macro_month_r(end,"end")
  if(start>end) stop("Macro start must be no later than end",call.=FALSE)
  # Subtract whole calendar months without day-of-month drift.
  number <- as.integer(format(start,"%Y"))*12L+as.integer(format(start,"%m"))-1L-12L
  warmup <- as.Date(sprintf("%04d-%02d-01",number%/%12L,number%%12L+1L))
  list(start=start,end=end,warmup=warmup,required=format(seq(warmup,end,by="month"),"%Y-%m"),
       run=format(seq(start,end,by="month"),"%Y-%m"))
}

.macro_require_r <- function() {
  for (package in c("jsonlite","digest"))
    if(!requireNamespace(package,quietly=TRUE)) stop("Install R dependencies with r/setup.R; missing ",package,call.=FALSE)
}

.macro_is_link_r <- function(path) {
  target <- Sys.readlink(path)
  length(target)==1L && !is.na(target) && nzchar(target)
}

.macro_regular_file_r <- function(path,label) {
  if(.macro_is_link_r(path)) stop("Macro ",label," must not be a symbolic link",call.=FALSE)
  if(!file.exists(path) || dir.exists(path)) stop("Missing macro ",label,call.=FALSE)
  invisible(path)
}

.macro_clean_html_r <- function(text) {
  text <- gsub("<[^>]*>","",text,perl=TRUE)
  text <- gsub("&nbsp;|&#160;"," ",text,perl=TRUE)
  trimws(gsub("[[:space:]]+"," ",text,perl=TRUE))
}

parse_fred_monthly_r <- function(path,series) {
  if(!series %in% names(macro_series_spec_r())) stop("Unsupported macro series ",series,call.=FALSE)
  .macro_regular_file_r(path,paste0("source file for ",series))
  raw <- readBin(path,"raw",n=file.info(path)$size)
  if(!length(raw) || any(raw==as.raw(0))) stop(series," source file is empty or contains a NUL byte",call.=FALSE)
  text <- rawToChar(raw)
  if(grepl("^[[:space:]]*<![Dd][Oo][Cc][Tt][Yy][Pp][Ee]|^[[:space:]]*<[Hh][Tt][Mm][Ll]",text)) {
    # The official /data/SERIES.txt route currently serves a full HTML data table.
    # Only the declared observations table is accepted; navigation/date snippets
    # elsewhere in the HTML cannot be mistaken for observations.
    identity <- paste0("(?s)<th[^>]*>\\s*Series ID\\s*</th>\\s*<td[^>]*>\\s*",series,"\\s*</td>")
    if(!grepl(identity,text,perl=TRUE)) stop(series," FRED table metadata does not match series identity",call.=FALSE)
    if(!grepl("(?s)<th[^>]*>\\s*Frequency\\s*</th>\\s*<td[^>]*>\\s*Monthly\\s*</td>",text,perl=TRUE))
      stop(series," FRED table metadata must identify Monthly frequency",call.=FALSE)
    table_match <- regexpr('(?s)<table[^>]*id=["\x27]data-table-observations["\x27][^>]*>.*?</table>',text,perl=TRUE)
    if(table_match[1]<0) stop(series," official observations table is missing",call.=FALSE)
    table <- regmatches(text,table_match)
    rows <- regmatches(table,gregexpr("(?s)<tr[^>]*>.*?</tr>",table,perl=TRUE))[[1]]
    parsed <- lapply(rows,function(row) {
      cells <- regmatches(row,gregexpr("(?s)<t[hd][^>]*>.*?</t[hd]>",row,perl=TRUE))[[1]]
      if(length(cells)!=2L) stop(series," observations table row must contain two columns",call.=FALSE)
      .macro_clean_html_r(cells)
    })
    if(!length(parsed) || !identical(toupper(parsed[[1]]),c("DATE","VALUE")))
      stop(series," observations table has unexpected column headers",call.=FALSE)
    matrix <- do.call(rbind,parsed[-1])
    data <- data.frame(Date=matrix[,1],Value=matrix[,2],stringsAsFactors=FALSE)
    # FRED renders only the first 1,000 observations as table rows. Its own
    # extra-rows container supplies the remaining records to the same table.
    extra_match <- regexpr('(?s)<div[^>]*id=["\x27]extra-rows["\x27][^>]*>.*?</div>',text,perl=TRUE)
    if(extra_match[1]>=0) {
      extra <- .macro_clean_html_r(regmatches(text,extra_match))
      records <- strsplit(extra,"#",fixed=TRUE)[[1]]
      records <- trimws(records[nzchar(trimws(records))])
      more <- lapply(records,function(record) {
        parts <- strsplit(record,"|",fixed=TRUE)[[1]]
        if(length(parts)!=2L) stop(series," official extra observation has invalid columns",call.=FALSE)
        trimws(parts)
      })
      if(length(more)) {
        matrix <- do.call(rbind,more)
        data <- rbind(data,data.frame(Date=matrix[,1],Value=matrix[,2],stringsAsFactors=FALSE))
      }
    }
  } else {
    counts <- count.fields(path,sep=",",quote='"',comment.char="",blank.lines.skip=TRUE)
    if(!length(counts) || any(counts!=2L)) stop(series," CSV must have exactly two columns per row",call.=FALSE)
    data <- tryCatch(read.csv(path,check.names=FALSE,stringsAsFactors=FALSE,colClasses="character",na.strings=NULL),
                     error=function(error) stop(series," CSV could not be parsed",call.=FALSE))
    if(!identical(names(data),c("observation_date",series)) && !identical(names(data),c("DATE",series)))
      stop(series," CSV columns must be observation_date (or DATE) and ",series,call.=FALSE)
    names(data) <- c("Date","Value")
  }
  if(!nrow(data)) stop(series," has no monthly observations",call.=FALSE)
  dates <- suppressWarnings(as.Date(data$Date,format="%Y-%m-%d"))
  valid <- grepl("^[0-9]{4}-[0-9]{2}-01$",data$Date) & !is.na(dates) & format(dates,"%Y-%m-%d")==data$Date
  if(any(!valid)) stop(series," must contain literal first-of-month dates; invalid month ",data$Date[which(!valid)[1]],call.=FALSE)
  period <- substr(data$Date,1,7)
  if(anyDuplicated(period)) stop(series," has a duplicate month ",period[duplicated(period)][1],call.=FALSE)
  numeric_value <- suppressWarnings(as.numeric(data$Value))
  # Missing values are retained here, then rejected with exact series/month if
  # requested. Unneeded historical missing values do not invalidate later runs.
  answer <- data.frame(Period=period,Value=numeric_value,stringsAsFactors=FALSE)
  answer <- answer[order(answer$Period),,drop=FALSE]
  rownames(answer) <- NULL
  attr(answer,"official_missing_periods") <- period[trimws(data$Value)=="."]
  answer
}

.macro_validate_values_r <- function(data,series,required,allow_known_cpi_gap=FALSE) {
  official_missing <- attr(data,"official_missing_periods")
  missing <- setdiff(required,data$Period)
  if(length(missing)) stop(series," missing required month ",missing[1],call.=FALSE)
  data <- data[match(required,data$Period),,drop=FALSE]
  bad <- !is.finite(data$Value)
  allowed <- isTRUE(allow_known_cpi_gap) & series=="CPIAUCSL" & data$Period=="2025-10" &
    data$Period %in% official_missing & is.na(data$Value)
  if(any(bad & !allowed)) stop(series," missing or invalid value for ",data$Period[which(bad & !allowed)[1]],call.=FALSE)
  if(series=="CPIAUCSL" && any(data$Value<=0,na.rm=TRUE))
    stop(series," must be positive for ",data$Period[which(data$Value<=0)[1]],call.=FALSE)
  if(series=="FEDFUNDS" && any(data$Value<0))
    stop(series," rate must be nonnegative for ",data$Period[which(data$Value<0)[1]],call.=FALSE)
  if(series=="USREC" && any(!data$Value %in% c(0,1)))
    stop(series," must be 0 or 1 for ",data$Period[which(!data$Value %in% c(0,1))[1]],call.=FALSE)
  rownames(data) <- NULL
  data
}

.macro_gap_record_r <- function() list(series="CPIAUCSL",Period="2025-10",
  reason="No published all-items CPI for October 2025 following the federal funding lapse; no value imputed.",
  source_url="https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm")

.macro_download_file_r <- function(url,path) {
  old <- options(timeout=max(60,getOption("timeout",60)))
  on.exit(options(old),add=TRUE)
  status <- suppressWarnings(utils::download.file(url,path,mode="wb",quiet=TRUE,method="libcurl"))
  if(!identical(as.integer(status),0L)) stop("Download did not complete",call.=FALSE)
  invisible(path)
}

download_macro_snapshot_r <- function(start,end,output,fetch=.macro_download_file_r,allow_known_cpi_gap=FALSE) {
  .macro_require_r()
  if(!is.logical(allow_known_cpi_gap) || length(allow_known_cpi_gap)!=1L || is.na(allow_known_cpi_gap))
    stop("allow_known_cpi_gap must be explicitly TRUE or FALSE",call.=FALSE)
  range <- .macro_range_r(start,end)
  output <- path.expand(output)
  if(file.exists(output) || dir.exists(output) || .macro_is_link_r(output))
    stop("Macro snapshot output already exists: ",output,call.=FALSE)
  parent <- dirname(output)
  dir.create(parent,recursive=TRUE,showWarnings=FALSE)
  stage <- tempfile(".etf-macro-",tmpdir=parent)
  dir.create(stage)
  on.exit(unlink(stage,recursive=TRUE),add=TRUE)
  dir.create(file.path(stage,"raw"))
  spec <- macro_series_spec_r()
  urls <- raw_hashes <- normalized_hashes <- missing_observations <- list()
  for(series in names(spec)) {
    endpoints <- c(paste0("https://fred.stlouisfed.org/graph/graph.csv?id=",series,
                    "&cosd=",range$warmup,"&coed=",format(seq(range$end,by="month",length.out=2L)[2]-1L,"%Y-%m-%d")),
                   paste0("https://fred.stlouisfed.org/data/",series,".txt"))
    success <- FALSE
    raw_file <- file.path(stage,"raw",paste0(series,".source"))
    for(url in endpoints) {
      attempt <- tryCatch({
        fetch(url,raw_file)
        parsed <- parse_fred_monthly_r(raw_file,series)
        list(data=.macro_validate_values_r(parsed,series,range$required,allow_known_cpi_gap),url=url)
      },error=function(error) error)
      if(!inherits(attempt,"error")) {success<-TRUE;break}
      # A delivered series with wrong observations is not a network issue: do
      # not hide a data-quality failure by trying a different response.
      if(file.exists(raw_file) && file.info(raw_file)$size>0 &&
         grepl(paste0("^",series),conditionMessage(attempt))) stop(conditionMessage(attempt),call.=FALSE)
      if(file.exists(raw_file)) unlink(raw_file)
    }
    if(!success) stop("FRED download failed for ",series,". Provide source-verifiable monthly CSV observations; no values were filled.",call.=FALSE)
    if(series=="CPIAUCSL" && anyNA(attempt$data$Value)) missing_observations <- list(.macro_gap_record_r())
    normalized_file <- paste0(series,".csv")
    write.csv(attempt$data,file.path(stage,normalized_file),row.names=FALSE,na="")
    urls[[series]] <- attempt$url
    normalized_hashes[[normalized_file]] <- digest::digest(file=file.path(stage,normalized_file),algo="sha256")
    raw_hashes[[paste0("raw/",series,".source")]] <- digest::digest(file=raw_file,algo="sha256")
  }
  metadata <- list(schema_version=1L,engine="native-R-FRED",provider="FRED, Federal Reserve Bank of St. Louis",
    requested_start=format(range$start,"%Y-%m"),requested_end=format(range$end,"%Y-%m"),warmup_start=format(range$warmup,"%Y-%m"),
    retrieved_at=format(Sys.time(),"%Y-%m-%dT%H:%M:%SZ",tz="UTC"),frequency="Monthly",series=spec,
    actual_download_urls=urls,normalized_hashes=normalized_hashes,raw_hashes=raw_hashes,
    retrospective_only=TRUE,revised_history=TRUE,point_in_time=FALSE,release_lag_modelled=FALSE,
    allow_known_cpi_gap=allow_known_cpi_gap,missing_policy=if(allow_known_cpi_gap) "explicit_known_cpi_gap" else "strict",
    missing_observations=missing_observations,
    thresholds=list(inflation_yoy_percent=3,rate_change_pp=.05,numerical_tolerance=1e-12),
    recession_convention="USREC trough method: period following peak through trough; retrospective NBER interpretation",
    cash_interest_remains_zero=TRUE)
  jsonlite::write_json(metadata,file.path(stage,"manifest.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
  # Validate the completed snapshot before it can become a successful output.
  load_macro_snapshot_r(stage,start,end,allow_known_cpi_gap=allow_known_cpi_gap)
  if(file.exists(output) || dir.exists(output) || .macro_is_link_r(output)) stop("Macro snapshot output already exists",call.=FALSE)
  if(!file.rename(stage,output)) stop("Could not publish the complete macro snapshot",call.=FALSE)
  invisible(output)
}

load_macro_snapshot_r <- function(directory,start,end,allow_known_cpi_gap=FALSE) {
  .macro_require_r()
  if(!is.logical(allow_known_cpi_gap) || length(allow_known_cpi_gap)!=1L || is.na(allow_known_cpi_gap))
    stop("allow_known_cpi_gap must be explicitly TRUE or FALSE",call.=FALSE)
  range <- .macro_range_r(start,end)
  if(.macro_is_link_r(directory)) stop("Macro snapshot directory must not be a symbolic link",call.=FALSE)
  manifest_file <- file.path(directory,"manifest.json")
  .macro_regular_file_r(manifest_file,"manifest.json")
  meta <- tryCatch(jsonlite::fromJSON(manifest_file,simplifyVector=FALSE),error=function(error) stop("Macro manifest.json is invalid",call.=FALSE))
  if(!identical(meta$schema_version,1L) && !identical(meta$schema_version,1)) stop("Unsupported macro snapshot schema",call.=FALSE)
  if(!identical(meta$engine,"native-R-FRED") || !identical(meta$frequency,"Monthly") ||
     !isTRUE(meta$retrospective_only) || !isTRUE(meta$revised_history) || !identical(meta$point_in_time,FALSE) ||
     !identical(meta$release_lag_modelled,FALSE) || !isTRUE(meta$cash_interest_remains_zero))
    stop("Macro metadata must identify revised retrospective monthly observations and unchanged zero cash interest",call.=FALSE)
  if(!is.logical(meta$allow_known_cpi_gap) || length(meta$allow_known_cpi_gap)!=1L || is.na(meta$allow_known_cpi_gap) ||
     !identical(meta$missing_policy,if(isTRUE(meta$allow_known_cpi_gap)) "explicit_known_cpi_gap" else "strict") ||
     !is.list(meta$missing_observations) || length(meta$missing_observations)>1L)
    stop("Macro missing-data permission metadata is invalid",call.=FALSE)
  if(length(meta$missing_observations)) {
    if(!isTRUE(meta$allow_known_cpi_gap) || !identical(meta$missing_observations[[1]],.macro_gap_record_r()))
      stop("Macro source gap is not the specific acknowledged official observation",call.=FALSE)
    if(!isTRUE(allow_known_cpi_gap)) stop("This snapshot retains the official CPI 2025-10 gap; explicit allow_known_cpi_gap=TRUE is required",call.=FALSE)
  }
  if(!is.list(meta$thresholds) || !identical(as.numeric(meta$thresholds$inflation_yoy_percent),3) ||
     !identical(as.numeric(meta$thresholds$rate_change_pp),.05) || !identical(as.numeric(meta$thresholds$numerical_tolerance),1e-12))
    stop("Macro grouping thresholds do not match the fixed research settings",call.=FALSE)
  expected_spec <- macro_series_spec_r()
  if(!identical(names(meta$series),names(expected_spec))) stop("Macro metadata must contain exactly the three declared series",call.=FALSE)
  for(series in names(expected_spec)) {
    for(field in c("id","title","source","units","seasonal_adjustment","frequency","source_url","usage","citation"))
      if(!identical(meta$series[[series]][[field]],expected_spec[[series]][[field]]))
        stop("Macro ",series," metadata mismatch: ",field,call.=FALSE)
  }
  data <- list()
  for(series in names(expected_spec)) {
    filename <- paste0(series,".csv")
    path <- file.path(directory,filename)
    .macro_regular_file_r(path,filename)
    expected <- meta$normalized_hashes[[filename]]
    if(!is.character(expected) || length(expected)!=1L || is.na(expected) || !grepl("^[a-f0-9]{64}$",expected) ||
       !identical(digest::digest(file=path,algo="sha256"),expected))
      stop("Macro hash mismatch: ",filename,call.=FALSE)
    part <- tryCatch(read.csv(path,check.names=FALSE,stringsAsFactors=FALSE,colClasses="character",na.strings=NULL),
                     error=function(error) stop("Invalid normalized macro CSV: ",filename,call.=FALSE))
    if(!identical(names(part),c("Period","Value")) || !nrow(part) || anyDuplicated(part$Period) ||
       any(!grepl("^[0-9]{4}-(0[1-9]|1[0-2])$",part$Period)))
      stop(series," normalized monthly schema or dates are invalid",call.=FALSE)
    part$Value <- suppressWarnings(as.numeric(part$Value))
    if(series=="CPIAUCSL" && length(meta$missing_observations))
      attr(part,"official_missing_periods") <- "2025-10"
    data[[series]] <- .macro_validate_values_r(part,series,range$required,allow_known_cpi_gap)
  }
  # Raw bytes remain local and are checked when present. The normalized CSVs
  # plus their hashes are sufficient to replay the declared monthly analysis.
  allowed_raw <- paste0("raw/",names(expected_spec),".source")
  if(!is.list(meta$raw_hashes) || !setequal(names(meta$raw_hashes),allowed_raw)) stop("Macro raw source hash metadata is invalid",call.=FALSE)
  for(filename in allowed_raw) {
    value <- meta$raw_hashes[[filename]]
    if(!is.character(value) || length(value)!=1L || is.na(value) || !grepl("^[a-f0-9]{64}$",value)) stop("Invalid macro raw source hash",call.=FALSE)
    path <- file.path(directory,filename)
    if(file.exists(path)) {
      .macro_regular_file_r(path,filename)
      if(!identical(digest::digest(file=path,algo="sha256"),value)) stop("Macro raw source hash mismatch: ",filename,call.=FALSE)
    }
  }
  current <- match(range$run,range$required)
  cpi <- data$CPIAUCSL$Value
  fed <- data$FEDFUNDS$Value
  yoy <- 100*(cpi[current]/cpi[current-12L]-1)
  change <- fed[current]-fed[current-1L]
  tolerance <- 1e-12
  monthly <- data.frame(Period=range$run,CPIAUCSL=cpi[current],CPIYoYPercent=yoy,
    FEDFUNDS=fed[current],RateChangePP=change,USREC=data$USREC$Value[current],
    InflationGroup=ifelse(is.na(yoy),"Missing",ifelse(yoy>=3-tolerance,"InflationAtLeast3","InflationBelow3")),
    RateGroup=ifelse(change>.05+tolerance,"Rising",ifelse(change < -.05-tolerance,"Falling","Stable")),
    RecessionGroup=ifelse(data$USREC$Value[current]==1,"Recession","Expansion"),stringsAsFactors=FALSE)
  # Return only a fixed safe metadata schema: never echo arbitrary manifest keys.
  urls <- list()
  for(series in names(expected_spec)) {
    url <- meta$actual_download_urls[[series]]
    graph_pattern <- paste0("^https://fred[.]stlouisfed[.]org/graph/graph[.]csv[?]id=",series,
      "&cosd=[0-9]{4}-[0-9]{2}-[0-9]{2}&coed=[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    if(!is.character(url) || length(url)!=1L || is.na(url) ||
       (!identical(url,paste0("https://fred.stlouisfed.org/data/",series,".txt")) && !grepl(graph_pattern,url)))
      stop("Macro ",series," source URL metadata is invalid",call.=FALSE)
    urls[[series]] <- url
  }
  if(!is.character(meta$retrieved_at) || length(meta$retrieved_at)!=1L || is.na(meta$retrieved_at) ||
     !grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",meta$retrieved_at))
    stop("Macro retrieval timestamp is invalid",call.=FALSE)
  safe <- list(schema_version=1L,engine="native-R-FRED",provider="FRED, Federal Reserve Bank of St. Louis",
    requested_start=format(.macro_month_r(meta$requested_start),"%Y-%m"),
    requested_end=format(.macro_month_r(meta$requested_end),"%Y-%m"),
    warmup_start=format(.macro_month_r(meta$warmup_start),"%Y-%m"),
    retrieved_at=meta$retrieved_at,frequency="Monthly",series=expected_spec,
    actual_download_urls=urls,normalized_hashes=meta$normalized_hashes[paste0(names(expected_spec),".csv")],
    raw_hashes=meta$raw_hashes[allowed_raw],retrospective_only=TRUE,revised_history=TRUE,point_in_time=FALSE,
    release_lag_modelled=FALSE,thresholds=list(inflation_yoy_percent=3,rate_change_pp=.05,numerical_tolerance=1e-12),
    recession_convention="USREC trough method: period following peak through trough; retrospective NBER interpretation",
    cash_interest_remains_zero=TRUE,allow_known_cpi_gap=isTRUE(meta$allow_known_cpi_gap),missing_policy=meta$missing_policy,
    missing_observations=if(length(meta$missing_observations)) list(.macro_gap_record_r()) else list(),
    coverage=list(inflation_missing_months=as.list(monthly$Period[is.na(monthly$CPIYoYPercent)]),
      inflation_available_months=sum(!is.na(monthly$CPIYoYPercent)),
      rate_available_months=sum(is.finite(monthly$RateChangePP)),recession_available_months=sum(is.finite(monthly$USREC))))
  safe$analysis_start <- format(range$start,"%Y-%m")
  safe$analysis_end <- format(range$end,"%Y-%m")
  safe$observations <- nrow(monthly)
  list(monthly=monthly,metadata=safe)
}
