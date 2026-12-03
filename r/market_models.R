# Three monthly ETF proxies, OLS and fixed Bartlett/Newey-West covariance.
# Raw returns are used. Coefficients are sensitivities, not holding weights;
# the intercept is not a risk-free-adjusted alpha or a causal effect.

market_models_r <- function(panel) {
  required <- c("Period","EReturn","MReturn","Difference","StockReturn","BondReturn","GoldReturn","IncludeInRegression")
  if (!is.data.frame(panel) || !all(required %in% names(panel)))
    stop("Market panel is missing the required paired return columns.",call.=FALSE)
  terms <- c("Intercept","StockReturn","BondReturn","GoldReturn")
  models <- c("E","M","Difference")
  if (nrow(panel)) {
    if (anyNA(panel$Period) || any(!grepl("^[0-9]{4}-(0[1-9]|1[0-2])$",panel$Period)) ||
        anyDuplicated(panel$Period) || is.unsorted(panel$Period,strictly=TRUE))
      stop("Market months must be valid, unique, sorted; duplicates are not allowed.",call.=FALSE)
    month_number <- as.integer(substr(panel$Period,1,4))*12L+as.integer(substr(panel$Period,6,7))
    if (any(diff(month_number)!=1L)) stop("Market panel must contain consecutive calendar months.",call.=FALSE)
    flags <- panel$IncludeInRegression
    if (anyNA(flags) || any(!flags %in% c(0,1)) || flags[1]!=0 || (length(flags)>1 && any(flags[-1]!=1)))
      stop("Exclude only the initial build month; all later monthly rows must be included.",call.=FALSE)
    for (name in setdiff(required,c("Period","IncludeInRegression")))
      if (!is.numeric(panel[[name]]) || any(!is.finite(panel[[name]])))
        stop("Market panel needs complete finite numeric values: ",name,call.=FALSE)
    if (any(abs(panel$Difference-(panel$MReturn-panel$EReturn))>1e-12))
      stop("Difference must be the same-month paired MReturn minus EReturn.",call.=FALSE)
  }
  data <- panel[panel$IncludeInRegression==1,,drop=FALSE]
  n <- nrow(data)
  k <- 4L
  X <- if(n) cbind(Intercept=1,as.matrix(data[c("StockReturn","BondReturn","GoldReturn")])) else matrix(numeric(),0,k)
  decomposition <- if(n>=36L) qr(X,tol=1e-10) else NULL
  coefficient_rows <- diagnostic_rows <- list()
  for (model in models) {
    y <- if(model=="Difference") data$Difference else data[[paste0(model,"Return")]]
    status <- if(!nrow(panel)) "missing_proxies" else if(n<36L) "insufficient_history" else
      if(decomposition$rank<k) "rank_deficient" else
      if(max(y)-min(y)<=1e-12) "constant_outcome" else "ok"
    if(status=="ok") {
      # Use the same rank-revealing QR throughout. Squaring X's condition
      # number in solve(X'X) can fail even when the selected QR is full rank.
      fit <- tryCatch({
        estimate <- as.numeric(qr.coef(decomposition,y))
        residual <- as.numeric(qr.resid(decomposition,y))
        inverse_r <- backsolve(qr.R(decomposition),diag(k))
        influence <- matrix(NA_real_,n,k)
        influence[,decomposition$pivot] <- (qr.Q(decomposition)*residual)%*%t(inverse_r)
        if(any(!is.finite(c(estimate,residual,influence)))) NULL else
          list(estimate=estimate,residual=residual,influence=influence)
      },error=function(error) NULL)
      if(is.null(fit)) status <- "non_estimable"
    }
    for (lag in c(3L,6L,12L)) {
      lag_status <- status
      estimate <- se <- low <- high <- pvalue <- rep(NA_real_,k)
      r2 <- adjusted_r2 <- residual_sd <- NA_real_
      if(status=="ok") {
        residual <- fit$residual
        score <- fit$influence
        meat <- crossprod(score)
        for (distance in seq_len(lag)) {
          pair <- crossprod(score[(distance+1L):n,,drop=FALSE],score[seq_len(n-distance),,drop=FALSE])
          meat <- meat+(1-distance/(lag+1L))*(pair+t(pair))
        }
        covariance <- meat*n/(n-k)
        variance <- diag(covariance)
        if(any(!is.finite(variance)) || any(variance < -1e-14)) {
          lag_status <- "non_estimable"
        } else {
          estimate <- fit$estimate
          se <- sqrt(pmax(variance,0))
          critical <- qt(.975,df=n-k)
          low <- estimate-critical*se
          high <- estimate+critical*se
          pvalue <- ifelse(se>0,2*pt(-abs(estimate/se),df=n-k),NA_real_)
          sse <- sum(residual^2)
          tss <- sum((y-mean(y))^2)
          r2 <- 1-sse/tss
          adjusted_r2 <- 1-(1-r2)*(n-1)/(n-k)
          residual_sd <- sqrt(sse/(n-k))
        }
      }
      coefficient_rows[[length(coefficient_rows)+1L]] <- data.frame(Model=model,Lag=lag,Primary=as.integer(lag==6L),
        Term=terms,N=n,Estimate=estimate,SE=se,Lower95=low,Upper95=high,PValue=pvalue,Status=lag_status,stringsAsFactors=FALSE)
      diagnostic_rows[[length(diagnostic_rows)+1L]] <- data.frame(Model=model,Lag=lag,Primary=as.integer(lag==6L),
        N=n,K=k,R2=r2,AdjustedR2=adjusted_r2,ResidualSD=residual_sd,Status=lag_status,stringsAsFactors=FALSE)
    }
  }
  list(factor_coefficients=do.call(rbind,coefficient_rows),factor_diagnostics=do.call(rbind,diagnostic_rows))
}

# Groups are descriptive slices of noncontiguous months, never artificial paths.
economic_regimes_r <- function(panel,macro) {
  empty <- data.frame(Dimension=character(),Group=character(),N=integer(),EMean=double(),MMean=double(),DifferenceMean=double(),
    MWinFrequency=double(),ECashMean=double(),MCashMean=double(),MinEMonth=double(),MinMMonth=double(),Status=character())
  if(!nrow(panel)) return(empty)
  if(!is.data.frame(macro) || !all(c("Period","InflationGroup","RateGroup","RecessionGroup") %in% names(macro)) ||
      anyDuplicated(macro$Period)) stop("Macro groups require one row per month.",call.=FALSE)
  if(!identical(as.character(panel$Period),as.character(macro$Period)))
    stop("Macro and portfolio periods must match exactly; no implicit intersection.",call.=FALSE)
  keep <- panel$IncludeInRegression==1L
  paired <- panel[keep,,drop=FALSE]
  groups <- macro[keep,,drop=FALSE]
  rows <- list()
  for(dimension in c("Inflation","Rate","Recession")) {
    labels <- groups[[paste0(dimension,"Group")]]
    if(anyNA(labels) || any(!nzchar(labels))) stop("Missing economic group label: ",dimension,call.=FALSE)
    for(label in sort(unique(labels))) {
      part <- paired[labels==label,,drop=FALSE]
      n <- nrow(part)
      if(label=="Missing") {
        rows[[length(rows)+1L]] <- data.frame(Dimension=dimension,Group=label,N=n,EMean=NA_real_,MMean=NA_real_,
          DifferenceMean=NA_real_,MWinFrequency=NA_real_,ECashMean=NA_real_,MCashMean=NA_real_,MinEMonth=NA_real_,MinMMonth=NA_real_,
          Status="missing_data",stringsAsFactors=FALSE)
        next
      }
      rows[[length(rows)+1L]] <- data.frame(Dimension=dimension,Group=label,N=n,EMean=mean(part$EReturn),MMean=mean(part$MReturn),
        DifferenceMean=mean(part$Difference),MWinFrequency=mean(part$Difference>1e-12),
        ECashMean=mean(part$ECashWeight),MCashMean=mean(part$MCashWeight),MinEMonth=min(part$EReturn),MinMMonth=min(part$MReturn),
        Status=if(n<24L) "limited_sample" else "descriptive",stringsAsFactors=FALSE)
    }
  }
  if(length(rows)) do.call(rbind,rows) else empty
}
